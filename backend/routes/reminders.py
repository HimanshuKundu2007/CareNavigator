from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
import models
from services.audit_service import log_audit
from services.scheduler_service import escalate_overdue_tickets, get_scheduler_status, process_due_reminders

router = APIRouter(prefix="/api/reminders", tags=["Smart Reminders (APScheduler)"])


class ReminderCreate(BaseModel):
    patient_id: int
    appointment_id: Optional[int] = None
    channel: str = "in_app"  # in_app / voice_call / sms
    message: str
    hours_from_now: int = 24


def _serialize(r: models.Reminder, patient_map: dict[int, models.Patient]):
    p = patient_map.get(r.patient_id)
    return {
        "id": r.id,
        "patient_id": r.patient_id,
        "patient_name": p.full_name if p else f"Patient #{r.patient_id}",
        "appointment_id": r.appointment_id,
        "channel": r.channel,
        "message": r.message,
        "scheduled_for": r.scheduled_for.isoformat(),
        "status": r.status,
        "delivery_note": r.delivery_note,
        "created_at": r.created_at.isoformat(),
        "sent_at": r.sent_at.isoformat() if r.sent_at else None,
    }


@router.get("/status")
def reminder_scheduler_status():
    return get_scheduler_status()


@router.get("")
def list_reminders(db: Session = Depends(get_db)):
    items = db.query(models.Reminder).order_by(models.Reminder.id.desc()).all()
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return [_serialize(r, patient_map) for r in items]


@router.post("", status_code=201)
def create_reminder(payload: ReminderCreate, db: Session = Depends(get_db)):
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    if payload.channel not in ("in_app", "voice_call", "sms"):
        raise HTTPException(status_code=400, detail="Channel must be in_app, voice_call, or sms.")

    scheduled_for = datetime.now(timezone.utc) + timedelta(hours=max(0, payload.hours_from_now))
    status = "scheduled" if payload.channel == "in_app" else "pending_provider"
    note = (
        "Queued for APScheduler in-app delivery."
        if payload.channel == "in_app"
        else f"Awaiting confirmed {payload.channel} provider delivery (never falsely marked sent)."
    )
    rem = models.Reminder(
        patient_id=payload.patient_id,
        appointment_id=payload.appointment_id,
        channel=payload.channel,
        message=payload.message.strip(),
        scheduled_for=scheduled_for,
        status=status,
        delivery_note=note,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)

    log_audit(
        db,
        action="REMINDER_SCHEDULED",
        description=f"Scheduled reminder #{rem.id} ({rem.channel}) for {patient.full_name}.",
        patient_id=patient.id,
    )
    return _serialize(rem, {patient.id: patient})


@router.post("/run-due")
def run_due_now():
    count = process_due_reminders()
    return {"processed": count}


@router.post("/escalate-overdue")
def escalate_overdue_now():
    count = escalate_overdue_tickets()
    return {"escalated": count}


@router.post("/{reminder_id}/cancel")
def cancel_reminder(reminder_id: int, db: Session = Depends(get_db)):
    rem = db.query(models.Reminder).filter(models.Reminder.id == reminder_id).first()
    if not rem:
        raise HTTPException(status_code=404, detail="Reminder not found")
    rem.status = "cancelled"
    rem.delivery_note = "Cancelled by staff."
    db.commit()
    return {"id": rem.id, "status": rem.status}

