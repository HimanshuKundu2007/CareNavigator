from datetime import datetime, timezone
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from config import get_indian_caller_id, get_sip_provider, is_telephony_configured
from database import get_db
import models
from services.audit_service import log_audit
from services.telephony.provider import (
    get_telephony_provider,
    is_valid_indian_mobile,
    normalize_indian_phone,
    verify_webhook_signature,
)

router = APIRouter(prefix="/api/calls", tags=["Call Management & Indian SIP"])


class OutboundCallRequest(BaseModel):
    patient_id: int
    to_number: Optional[str] = None
    language: str = "Hindi"
    consent_confirmed: bool = False


class CallWebhookPayload(BaseModel):
    provider_call_id: Optional[str] = None
    status: Optional[str] = None
    duration_seconds: Optional[int] = None
    transcript_line: Optional[str] = None
    speaker: Optional[str] = "patient"


def _serialize_call(c: models.Call, patient_map: dict[int, models.Patient]):
    p = patient_map.get(c.patient_id) if c.patient_id else None
    raw_actions = c.actions_performed_json
    if isinstance(raw_actions, list):
        actions = raw_actions
    else:
        try:
            actions = json.loads(raw_actions or "[]")
            if isinstance(actions, str):
                actions = json.loads(actions)
            if not isinstance(actions, list):
                actions = []
        except Exception:
            actions = []
    return {
        "id": c.id,
        "patient_id": c.patient_id,
        "patient_name": p.full_name if p else "Unknown Caller",
        "direction": c.direction,
        "provider": c.provider,
        "provider_call_id": c.provider_call_id,
        "from_number": c.from_number,
        "to_number": c.to_number,
        "language": c.language,
        "status": c.status,
        "duration_seconds": c.duration_seconds,
        "consent_obtained": c.consent_obtained,
        "summary": c.summary,
        "actions_performed": actions,
        "error_message": c.error_message,
        "started_at": c.started_at.isoformat(),
        "ended_at": c.ended_at.isoformat() if c.ended_at else None,
        "transcripts": [
            {
                "id": t.id,
                "speaker": t.speaker,
                "text": t.text,
                "language": t.language,
                "timestamp": t.timestamp.isoformat(),
            }
            for t in c.transcripts
        ],
    }


@router.get("/provider-status")
def provider_status():
    return {
        "sip_provider": get_sip_provider(),
        "configured": is_telephony_configured(),
        "caller_id": get_indian_caller_id() or None,
        "supported_providers": ["plivo", "exotel"],
        "note": (
            "Indian SIP/telephony provider is configured and ready."
            if is_telephony_configured()
            else "No paid telecom provider configured yet. Outbound calls will honestly report 'unconfigured' and will NOT pretend a call was placed."
        ),
    }


@router.get("")
def list_calls(
    direction: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(models.Call)
    if direction in ("inbound", "outbound"):
        query = query.filter(models.Call.direction == direction)
    calls = query.order_by(models.Call.id.desc()).all()
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return [_serialize_call(c, patient_map) for c in calls]


@router.post("/outbound")
def initiate_outbound_call(payload: OutboundCallRequest, db: Session = Depends(get_db)):
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    if patient.opted_out or patient.consent_status != "Granted":
        raise HTTPException(
            status_code=403,
            detail="Blocked: calls are strictly restricted to consented, non-opted-out patients.",
        )

    if not payload.consent_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Consent required: confirm recipient consent for AI calling/recording before initiating an outbound call.",
        )

    raw_number = (payload.to_number or patient.phone).strip()
    norm_number = normalize_indian_phone(raw_number)
    if not is_valid_indian_mobile(norm_number):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid Indian mobile number '{raw_number}'. Expected format: +91 followed by 10 digits starting with 6-9.",
        )

    provider = get_telephony_provider()
    call = models.Call(
        patient_id=patient.id,
        direction="outbound",
        provider=provider.name,
        from_number=get_indian_caller_id() or None,
        to_number=norm_number,
        language=payload.language,
        status="initiated",
        consent_obtained=True,
        summary="Outbound call requested via CareNavigator.",
    )
    db.add(call)
    db.commit()
    db.refresh(call)

    result = provider.place_outbound_call(to_number=norm_number, call_id=call.id, language=payload.language)
    call.status = result.status
    call.provider_call_id = result.provider_call_id
    call.error_message = result.error
    if not result.ok:
        call.ended_at = datetime.now(timezone.utc)
        call.summary = (
            f"Call NOT placed ({result.status}). {result.error}"
        )
    db.commit()
    db.refresh(call)

    # Record consent
    db.add(models.UserConsent(
        patient_id=patient.id,
        consent_type="ai_call",
        granted=True,
        channel="outbound_call_admin",
    ))
    db.commit()

    log_audit(
        db,
        action="OUTBOUND_CALL_ATTEMPT",
        description=f"Outbound call #{call.id} to {patient.full_name} ({norm_number}) via {provider.name} -> status: {call.status}.",
        patient_id=patient.id,
    )

    patient_map = {patient.id: patient}
    return _serialize_call(call, patient_map)


@router.post("/webhook/{provider_name}")
async def telephony_webhook(
    provider_name: str,
    request: Request,
    x_carenav_signature: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if not verify_webhook_signature(raw_body, x_carenav_signature):
        raise HTTPException(status_code=403, detail="Invalid or missing webhook signature.")

    try:
        data = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception:
        data = {}

    provider_call_id = data.get("provider_call_id") or data.get("CallSid") or data.get("RequestUUID")
    if not provider_call_id:
        return {"ok": True, "ignored": True}

    call = db.query(models.Call).filter(models.Call.provider_call_id == provider_call_id).first()
    if not call:
        return {"ok": True, "found": False}

    if data.get("status"):
        call.status = str(data["status"]).lower()
    if data.get("duration_seconds") is not None:
        call.duration_seconds = int(data["duration_seconds"])
    if call.status in ("completed", "failed"):
        call.ended_at = datetime.now(timezone.utc)

    if data.get("transcript_line"):
        db.add(models.CallTranscript(
            call_id=call.id,
            speaker=data.get("speaker", "patient"),
            text=str(data["transcript_line"]),
            language=call.language,
        ))
    db.commit()
    return {"ok": True, "call_id": call.id, "status": call.status}

