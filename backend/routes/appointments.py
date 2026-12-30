from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
import models
from schemas import (
    AppointmentCreate,
    AppointmentOut,
    CancelSessionRequest,
    RescheduleRequest,
    SlotOut,
)
from services.appointment_service import (
    cancel_doctor_session,
    confirm_rebook_appointment,
    create_appointment,
    get_available_slots,
    reschedule_appointment,
)
from services.audit_service import log_audit

router = APIRouter(prefix="/api/appointments", tags=["Appointments"])


def _serialize_appt(a: models.Appointment, patient_map: dict[int, models.Patient]) -> AppointmentOut:
    p = patient_map.get(a.patient_id)
    return AppointmentOut(
        id=a.id,
        request_id=a.request_id,
        patient_id=a.patient_id,
        patient_name=p.full_name if p else f"Patient #{a.patient_id}",
        patient_language=p.preferred_language if p else None,
        doctor_name=a.doctor_name,
        department=a.department,
        appointment_date=a.appointment_date,
        appointment_time=a.appointment_time,
        status=a.status,
        reminder_status=a.reminder_status,
        proposed_slot_id=a.proposed_slot_id,
        rebooking_status=a.rebooking_status or "none",
        notes=a.notes,
        created_at=a.created_at,
    )


@router.get("", response_model=List[AppointmentOut])
def list_appointments(
    status: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(models.Appointment)
    if status:
        query = query.filter(models.Appointment.status == status)
    if department:
        query = query.filter(models.Appointment.department.ilike(department))
    appts = query.order_by(models.Appointment.id.desc()).all()
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return [_serialize_appt(a, patient_map) for a in appts]


@router.get("/slots", response_model=List[SlotOut])
def list_slots(
    department: Optional[str] = Query(default=None),
    doctor_name: Optional[str] = Query(default=None),
    date: Optional[str] = Query(default=None),
    available_only: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    if available_only:
        return get_available_slots(db, department=department, doctor_name=doctor_name, date_filter=date)
    query = db.query(models.AppointmentSlot)
    if department:
        query = query.filter(models.AppointmentSlot.department.ilike(department))
    if doctor_name:
        query = query.filter(models.AppointmentSlot.doctor_name.ilike(doctor_name))
    if date:
        query = query.filter(models.AppointmentSlot.appointment_date.ilike(date))
    return query.order_by(
        models.AppointmentSlot.appointment_date,
        models.AppointmentSlot.appointment_time,
    ).all()


@router.post("", response_model=AppointmentOut, status_code=201)
def create_appt(payload: AppointmentCreate, db: Session = Depends(get_db)):
    appt, err = create_appointment(
        db,
        patient_id=payload.patient_id,
        doctor_name=payload.doctor_name,
        department=payload.department,
        appointment_date=payload.appointment_date,
        appointment_time=payload.appointment_time,
        status=payload.status or "Pending",
        notes=payload.notes,
        request_id=payload.request_id,
    )
    if err or not appt:
        raise HTTPException(status_code=400, detail=err or "Failed to create appointment")
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_appt(appt, patient_map)


@router.post("/{appointment_id}/confirm", response_model=AppointmentOut)
def confirm_appt(appointment_id: int, db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.status = "Confirmed"
    db.commit()
    db.refresh(appt)
    log_audit(
        db,
        action="APPOINTMENT_CONFIRMED",
        description=f"Manually confirmed appointment #{appt.id} ({appt.department}, {appt.appointment_date} {appt.appointment_time}).",
        patient_id=appt.patient_id,
    )
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_appt(appt, patient_map)


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appt(appointment_id: int, db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.status = "Cancelled"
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
    db.commit()
    db.refresh(appt)
    log_audit(
        db,
        action="APPOINTMENT_CANCELLED",
        description=f"Cancelled appointment #{appt.id}. Old slot released.",
        patient_id=appt.patient_id,
    )
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_appt(appt, patient_map)


@router.post("/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule_appt(
    appointment_id: int,
    payload: RescheduleRequest,
    db: Session = Depends(get_db),
):
    updated, err = reschedule_appointment(
        db,
        appointment_id=appointment_id,
        new_slot_id=payload.new_slot_id,
        new_date=payload.new_date,
        new_time=payload.new_time,
        confirmed=payload.confirmed,
        reason=payload.reason,
    )
    if err or not updated:
        raise HTTPException(status_code=400, detail=err or "Rescheduling failed")
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_appt(updated, patient_map)


@router.post("/{appointment_id}/reminder")
def send_reminder(appointment_id: int, db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.reminder_status = "Sent"
    db.commit()
    log_audit(
        db,
        action="REMINDER_SENT",
        description=f"Sent appointment reminder for #{appt.id} ({appt.department}, {appt.appointment_date} {appt.appointment_time}).",
        patient_id=appt.patient_id,
    )
    return {"id": appt.id, "reminder_status": appt.reminder_status}


@router.post("/cancel-session")
def cancel_session(payload: CancelSessionRequest, db: Session = Depends(get_db)):
    return cancel_doctor_session(
        db,
        doctor_name=payload.doctor_name,
        department=payload.department,
        appointment_date=payload.appointment_date,
        reason=payload.reason or "Doctor session cancelled",
    )


@router.post("/{appointment_id}/confirm-rebook", response_model=AppointmentOut)
def confirm_rebook(
    appointment_id: int,
    confirmed: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    updated, err = confirm_rebook_appointment(db, appointment_id=appointment_id, confirmed=confirmed)
    if err or not updated:
        raise HTTPException(status_code=400, detail=err or "Could not process rebooking confirmation")
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_appt(updated, patient_map)

