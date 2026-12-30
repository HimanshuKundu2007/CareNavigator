import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
import models
from schemas import PatientCreate, PatientOut, PatientUpdate
from services.audit_service import log_audit
from services.auth_service import hash_secret, require_roles

router = APIRouter(prefix="/api/patients", tags=["Patients"])

STAFF_ROLES = ["nurse", "supervisor", "admin"]


def _safe_json_list(raw):
    if isinstance(raw, list):
        return raw
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, str):
            parsed = json.loads(parsed)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _serialize_conversation_brief(c: models.Conversation):
    return {
        "id": c.id,
        "language": c.language,
        "status": c.status,
        "active_agent": c.active_agent,
        "transcript": c.transcript,
        "messages": _safe_json_list(c.messages_json),
        "created_at": c.created_at.isoformat(),
    }


@router.get("", response_model=List[PatientOut])
def list_patients(
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    staff: models.Patient = Depends(require_roles(STAFF_ROLES)),
):
    """Staff-only. Returns real patients only (excludes nurse/supervisor/admin accounts)."""
    query = db.query(models.Patient).filter(models.Patient.role == "patient")
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (models.Patient.full_name.ilike(like))
            | (models.Patient.phone.ilike(like))
            | (models.Patient.assigned_clinic.ilike(like))
            | (models.Patient.patient_code.ilike(like))
        )
    return query.order_by(models.Patient.id.asc()).all()


@router.get("/{patient_id}")
def get_patient_detail(
    patient_id: int,
    db: Session = Depends(get_db),
    staff: models.Patient = Depends(require_roles(STAFF_ROLES)),
):
    patient = (
        db.query(models.Patient)
        .filter(models.Patient.id == patient_id, models.Patient.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    appointments = (
        db.query(models.Appointment)
        .filter(models.Appointment.patient_id == patient_id)
        .order_by(models.Appointment.id.desc())
        .all()
    )
    conversations = (
        db.query(models.Conversation)
        .filter(models.Conversation.patient_id == patient_id)
        .order_by(models.Conversation.id.desc())
        .all()
    )
    tickets = (
        db.query(models.CareTicket)
        .filter(models.CareTicket.patient_id == patient_id)
        .order_by(models.CareTicket.id.desc())
        .all()
    )

    return {
        "patient": PatientOut.model_validate(patient),
        "appointments": [
            {
                "id": a.id,
                "doctor_name": a.doctor_name,
                "department": a.department,
                "appointment_date": a.appointment_date,
                "appointment_time": a.appointment_time,
                "status": a.status,
                "reminder_status": a.reminder_status,
                "notes": a.notes,
                "created_at": a.created_at.isoformat(),
            }
            for a in appointments
        ],
        "conversations": [_serialize_conversation_brief(c) for c in conversations],
        "tickets": [
            {
                "id": t.id,
                "ticket_type": t.ticket_type,
                "issue": t.issue,
                "assigned_staff": t.assigned_staff,
                "deadline": t.deadline,
                "priority": t.priority,
                "status": t.status,
                "notes": t.notes,
                "created_at": t.created_at.isoformat(),
            }
            for t in tickets
        ],
    }


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(
    payload: PatientCreate,
    db: Session = Depends(get_db),
    staff: models.Patient = Depends(require_roles(STAFF_ROLES)),
):
    patient = models.Patient(
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        role="patient",
        preferred_language=payload.preferred_language,
        assigned_clinic=payload.assigned_clinic,
        consent_status=payload.consent_status,
        pin_hash=hash_secret("1234"),  # Demo Clinic PIN
        is_demo=True,
    )
    db.add(patient)
    db.flush()
    patient.patient_code = f"PT-{1000 + patient.id}"
    db.commit()
    db.refresh(patient)

    log_audit(
        db,
        action="PATIENT_CREATED",
        description=f"Added demo patient {patient.full_name} ({patient.patient_code}, {patient.assigned_clinic}) by {staff.email}.",
        patient_id=patient.id,
    )
    return patient


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    db: Session = Depends(get_db),
    staff: models.Patient = Depends(require_roles(STAFF_ROLES)),
):
    patient = (
        db.query(models.Patient)
        .filter(models.Patient.id == patient_id, models.Patient.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(patient, key, value)

    db.commit()
    db.refresh(patient)

    log_audit(
        db,
        action="PATIENT_UPDATED",
        description=f"Updated patient record for {patient.full_name} ({patient.patient_code}) by {staff.email}.",
        patient_id=patient.id,
    )
    return patient


@router.delete("/{patient_id}")
def delete_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    staff: models.Patient = Depends(require_roles(STAFF_ROLES)),
):
    patient = (
        db.query(models.Patient)
        .filter(models.Patient.id == patient_id, models.Patient.role == "patient")
        .first()
    )
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    name = patient.full_name
    for appt in patient.appointments:
        if appt.status not in ("Cancelled", "Completed"):
            slot = (
                db.query(models.AppointmentSlot)
                .filter(
                    models.AppointmentSlot.department.ilike(appt.department),
                    models.AppointmentSlot.doctor_name.ilike(appt.doctor_name),
                    models.AppointmentSlot.appointment_date.ilike(appt.appointment_date),
                    models.AppointmentSlot.appointment_time.ilike(appt.appointment_time),
                )
                .first()
            )
            if slot:
                slot.is_available = True

    db.delete(patient)
    db.commit()

    log_audit(
        db,
        action="PATIENT_DELETED",
        description=f"Deleted demo patient {name} (ID #{patient_id}) by {staff.email} and released active slots.",
        patient_id=None,
    )
    return {"deleted": True, "patient_id": patient_id, "full_name": name}
