"""
Staff Login (RBAC with JWT), Clinic PIN Verification, Consent & Opt-Out routes (Step 4).
Demo accounts (fictional):
  - nurse@carenav.demo / nurse123       (role: nurse)
  - supervisor@carenav.demo / super123  (role: supervisor)
  - admin@carenav.demo / admin123       (role: admin)
Demo patient Clinic PIN: 1234
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
import models
from services.audit_service import log_audit
from services.auth_service import (
    create_access_token,
    get_current_staff,
    verify_secret,
)

router = APIRouter(prefix="/api/auth", tags=["Auth, Clinic PIN & Consent"])


class StaffLoginRequest(BaseModel):
    email: str
    password: str


class PinVerifyRequest(BaseModel):
    patient_id: int
    pin: str


class OptOutRequest(BaseModel):
    patient_id: int
    opted_out: bool = True
    reason: str | None = "Patient requested opt-out"


class ConsentUpdateRequest(BaseModel):
    patient_id: int
    consent_type: str = "ai_call"  # ai_call / call_recording / reminder_sms / data_processing
    granted: bool


@router.post("/login")
def staff_login(payload: StaffLoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.Patient).filter(models.Patient.email == payload.email.strip().lower()).first()
    if not user or user.role not in ("nurse", "supervisor", "admin") or not verify_secret(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid staff email or password.")
    token = create_access_token(user_id=user.id, role=user.role, email=user.email)
    log_audit(db, action="STAFF_LOGIN", description=f"Staff login: {user.email} (role={user.role}).", patient_id=user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
        },
    }


@router.get("/me")
def auth_me(user: models.Patient = Depends(get_current_staff)):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
    }


@router.post("/verify-pin")
def verify_clinic_pin(payload: PinVerifyRequest, db: Session = Depends(get_db)):
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    ok = verify_secret(payload.pin.strip(), patient.pin_hash)
    log_audit(
        db,
        action="CLINIC_PIN_VERIFIED" if ok else "CLINIC_PIN_FAILED",
        description=f"Clinic PIN verification {'succeeded' if ok else 'failed'} for {patient.full_name}.",
        patient_id=patient.id,
    )
    if not ok:
        raise HTTPException(status_code=403, detail="Invalid Clinic PIN.")
    return {"verified": True, "patient_id": patient.id, "full_name": patient.full_name}


@router.post("/opt-out")
def set_opt_out(payload: OptOutRequest, db: Session = Depends(get_db)):
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    patient.opted_out = payload.opted_out
    if payload.opted_out:
        patient.consent_status = "Declined"
    db.commit()
    log_audit(
        db,
        action="PATIENT_OPT_OUT" if payload.opted_out else "PATIENT_OPT_IN",
        description=f"{patient.full_name} set opted_out={payload.opted_out}. Reason: {payload.reason}",
        patient_id=patient.id,
    )
    return {"patient_id": patient.id, "opted_out": patient.opted_out, "consent_status": patient.consent_status}


@router.post("/consent")
def update_consent(payload: ConsentUpdateRequest, db: Session = Depends(get_db)):
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    record = models.UserConsent(
        patient_id=patient.id,
        consent_type=payload.consent_type,
        granted=payload.granted,
        channel="api",
    )
    db.add(record)
    if payload.consent_type == "ai_call":
        patient.consent_status = "Granted" if payload.granted else "Declined"
        if not payload.granted:
            patient.opted_out = True
    db.commit()
    db.refresh(record)
    log_audit(
        db,
        action="CONSENT_UPDATED",
        description=f"Consent '{payload.consent_type}' set to {payload.granted} for {patient.full_name}.",
        patient_id=patient.id,
    )
    return {"id": record.id, "patient_id": patient.id, "consent_type": record.consent_type, "granted": record.granted}
