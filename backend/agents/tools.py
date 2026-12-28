"""
Modular tools used by the central CareNavigator LangGraph agent (and LiveKit Voice Worker).
Every tool executes real database queries/mutations and logs an audit entry.
Never fabricates confirmations.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
import models
from services.appointment_service import (
    create_appointment,
    create_care_ticket_dedup,
    get_available_slots,
    get_primary_upcoming_appointment,
    reschedule_appointment,
)
from services.audit_service import log_audit

APPROVED_HEALTHCARE_INFO = {
    "cardiology": {
        "en": "Cardiology OPD is open Mon–Sat, 9:00 AM to 5:00 PM. Please bring your previous ECG reports and current medication list. For emergencies such as chest pain, call 112 / 108 immediately.",
        "hi": "Cardiology OPD Somwar se Shaniwar, subah 9 baje se shaam 5 baje tak khula hai. Kripya apni purani ECG report aur current dawai ki list saath laayein. Emergency mein turant 112 / 108 par call karein.",
    },
    "general medicine": {
        "en": "General Medicine OPD operates Mon–Sat, 9:00 AM to 6:00 PM. Please arrive 15 minutes early for vitals registration.",
        "hi": "General Medicine OPD Somwar se Shaniwar, subah 9 baje se shaam 6 baje tak khula hai. Kripya vitals ke liye 15 minute pehle aayein.",
    },
    "diabetes follow-up": {
        "en": "For Diabetes Follow-up visits, please bring your latest blood sugar log and HbA1c report if available. If advised fasting tests, please fast 8–10 hours prior.",
        "hi": "Diabetes Follow-up ke liye apni latest blood sugar log aur HbA1c report saath laayein. Agar fasting test bola gaya hai to 8–10 ghante pehle se fasting rakhein.",
    },
    "emergency": {
        "en": "In a medical emergency, call 112 (National Emergency) or 108 (Ambulance) immediately or go to the nearest hospital emergency department.",
        "hi": "Medical emergency mein turant 112 ya 108 par call karein ya nazdeeki hospital emergency jaayein.",
    },
}


def tool_check_availability(
    db: Session,
    department: Optional[str] = None,
    date_filter: Optional[str] = None,
) -> Dict[str, Any]:
    slots = get_available_slots(db, department=department, date_filter=date_filter)
    return {
        "ok": True,
        "count": len(slots),
        "slots": [
            {
                "id": s.id,
                "doctor_name": s.doctor_name,
                "department": s.department,
                "appointment_date": s.appointment_date,
                "appointment_time": s.appointment_time,
            }
            for s in slots
        ],
    }


def tool_book_appointment(
    db: Session,
    patient_id: int,
    doctor_name: str,
    department: str,
    appointment_date: str,
    appointment_time: str,
    notes: str = "Booked via CareNavigator AI Agent",
) -> Dict[str, Any]:
    appt, err = create_appointment(
        db,
        patient_id=patient_id,
        doctor_name=doctor_name,
        department=department,
        appointment_date=appointment_date,
        appointment_time=appointment_time,
        status="Confirmed",
        notes=notes,
    )
    if err or not appt:
        return {"ok": False, "error": err or "Booking failed"}
    return {
        "ok": True,
        "appointment_id": appt.id,
        "doctor_name": appt.doctor_name,
        "department": appt.department,
        "appointment_date": appt.appointment_date,
        "appointment_time": appt.appointment_time,
        "status": appt.status,
    }


def tool_reschedule_appointment(
    db: Session,
    appointment_id: int,
    new_slot_id: Optional[int] = None,
    new_date: Optional[str] = None,
    new_time: Optional[str] = None,
    confirmed: bool = False,
) -> Dict[str, Any]:
    updated, err = reschedule_appointment(
        db,
        appointment_id=appointment_id,
        new_slot_id=new_slot_id,
        new_date=new_date,
        new_time=new_time,
        confirmed=confirmed,
        reason="Confirmed via CareNavigator Central Agent",
    )
    if err or not updated:
        return {"ok": False, "error": err or "Reschedule failed"}
    return {
        "ok": True,
        "appointment_id": updated.id,
        "appointment_date": updated.appointment_date,
        "appointment_time": updated.appointment_time,
        "status": updated.status,
    }


def tool_cancel_appointment(db: Session, appointment_id: int, patient_id: int) -> Dict[str, Any]:
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        return {"ok": False, "error": "Appointment not found"}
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
    log_audit(
        db,
        action="TOOL_CANCEL_APPOINTMENT",
        description=f"Cancelled appointment #{appt.id} and released slot via central agent tool.",
        patient_id=patient_id,
    )
    return {"ok": True, "appointment_id": appt.id, "status": "Cancelled"}


def tool_get_appointment_details(db: Session, patient_id: int) -> Dict[str, Any]:
    appt = get_primary_upcoming_appointment(db, patient_id)
    if not appt:
        return {"ok": True, "found": False, "appointment": None}
    return {
        "ok": True,
        "found": True,
        "appointment": {
            "id": appt.id,
            "doctor_name": appt.doctor_name,
            "department": appt.department,
            "appointment_date": appt.appointment_date,
            "appointment_time": appt.appointment_time,
            "status": appt.status,
            "reminder_status": appt.reminder_status,
        },
    }


def tool_set_reminder(
    db: Session,
    patient_id: int,
    message: str,
    appointment_id: Optional[int] = None,
    channel: str = "in_app",
    hours_from_now: int = 24,
) -> Dict[str, Any]:
    scheduled_for = datetime.now(timezone.utc) + timedelta(hours=max(1, hours_from_now))
    status = "scheduled" if channel == "in_app" else "pending_provider"
    note = (
        "Scheduled with APScheduler (in-app notification)."
        if channel == "in_app"
        else f"Queued for {channel}; external telecom/SMS provider confirmation required before marking delivered."
    )
    reminder = models.Reminder(
        patient_id=patient_id,
        appointment_id=appointment_id,
        channel=channel,
        message=message,
        scheduled_for=scheduled_for,
        status=status,
        delivery_note=note,
    )
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    log_audit(
        db,
        action="TOOL_SET_REMINDER",
        description=f"Created reminder #{reminder.id} ({channel}) for patient #{patient_id}.",
        patient_id=patient_id,
    )
    return {
        "ok": True,
        "reminder_id": reminder.id,
        "channel": channel,
        "status": reminder.status,
        "scheduled_for": reminder.scheduled_for.isoformat(),
    }


def tool_create_nurse_escalation(
    db: Session,
    patient_id: int,
    ticket_type: str,
    issue: str,
    priority: str = "High",
    assigned_staff: str = "Nurse Priya (Triage)",
    dedup_key: Optional[str] = None,
) -> Dict[str, Any]:
    ticket, created = create_care_ticket_dedup(
        db,
        patient_id=patient_id,
        ticket_type=ticket_type,
        issue=issue,
        assigned_staff=assigned_staff,
        deadline="Immediate (15 mins)" if priority == "Urgent" else "Today, 4:00 PM",
        priority=priority,
        dedup_key=dedup_key,
    )
    return {
        "ok": True,
        "ticket_id": ticket.id,
        "created": created,
        "priority": ticket.priority,
        "status": ticket.status,
    }


def tool_get_healthcare_info(topic: str, language: str = "English") -> Dict[str, Any]:
    key = topic.strip().lower()
    lang_key = "hi" if language.lower() == "hindi" else "en"
    for k, vals in APPROVED_HEALTHCARE_INFO.items():
        if k in key or key in k:
            return {"ok": True, "topic": k, "info": vals[lang_key], "source": "Approved Hospital OPD Directory"}
    return {
        "ok": True,
        "topic": "general",
        "info": (
            "Hamari general OPD Somwar se Shaniwar subah 9 se shaam 6 baje tak khuli hai. Diagnosis ya dawai ki salah ke liye doctor ya nurse se milein."
            if lang_key == "hi"
            else "Our general OPD is open Mon–Sat, 9:00 AM to 6:00 PM. For medical diagnosis or prescriptions, please consult a qualified doctor."
        ),
        "source": "Approved Hospital OPD Directory",
    }


AVAILABLE_TOOLS: List[str] = [
    "check_availability",
    "book_appointment",
    "reschedule_appointment",
    "cancel_appointment",
    "get_appointment_details",
    "set_reminder",
    "create_nurse_escalation",
    "get_healthcare_info",
]

