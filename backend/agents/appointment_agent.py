from typing import Any, Dict, Optional, Tuple
from sqlalchemy.orm import Session
import models
from services.appointment_service import (
    get_available_slots,
    get_primary_upcoming_appointment,
    reschedule_appointment,
)
from services.audit_service import log_audit


def handle_check_availability(
    db: Session,
    patient: models.Patient,
    requested_day: Optional[str],
    requested_time: Optional[str],
    language: str,
) -> Tuple[str, Optional[Dict[str, Any]], list[str]]:
    appt = get_primary_upcoming_appointment(db, patient.id)
    if not appt:
        if language.lower() == "hindi":
            return (
                "Mujhe aapki koi upcoming appointment nahi mili. Kya aap hamari nursing team se baat karna chahenge?",
                None,
                ["Staff se baat karni hai"],
            )
        return (
            "I could not find an upcoming appointment on your record. Would you like to speak with our nursing team?",
            None,
            ["Talk to a nurse"],
        )

    slots = get_available_slots(db, department=appt.department, date_filter=requested_day)

    if requested_time and slots:
        exact = [s for s in slots if requested_time.lower() in s.appointment_time.lower()]
        if exact:
            slots = exact

    if not slots:
        # Offer any other available slot in the same department
        alt_slots = get_available_slots(db, department=appt.department)
        if alt_slots:
            options_str = ", ".join([f"{s.appointment_date} {s.appointment_time}" for s in alt_slots[:3]])
            first = alt_slots[0]
            pending = {
                "type": "reschedule",
                "appointment_id": appt.id,
                "new_slot_id": first.id,
                "new_date": first.appointment_date,
                "new_time": first.appointment_time,
                "department": appt.department,
            }
            if language.lower() == "hindi":
                day_label = requested_day or "us din"
                reply = (
                    f"{day_label} ko koi slot available nahi hai. "
                    f"{appt.department} ke liye yeh slots available hain: {options_str}. "
                    f"Kya main aapki appointment {first.appointment_date} {first.appointment_time} par reschedule kar doon?"
                )
                return reply, pending, ["Haan, kar do", "Nahi", "Staff se baat karni hai"]
            day_label = requested_day or "that day"
            reply = (
                f"There are no available slots on {day_label}. "
                f"Available {appt.department} slots are: {options_str}. "
                f"Would you like me to reschedule to {first.appointment_date} at {first.appointment_time}?"
            )
            return reply, pending, ["Yes, reschedule", "No", "Talk to a nurse"]

        if language.lower() == "hindi":
            return (
                f"Maaf kijiye, abhi {appt.department} mein koi available slot nahi mila. Kya main nursing team ke liye follow-up request bana doon?",
                None,
                ["Haan, staff se baat karni hai"],
            )
        return (
            f"Sorry, there are currently no open slots for {appt.department}. Would you like me to escalate this to our nursing team?",
            None,
            ["Talk to a nurse"],
        )

    chosen = slots[0]
    pending = {
        "type": "reschedule",
        "appointment_id": appt.id,
        "new_slot_id": chosen.id,
        "new_date": chosen.appointment_date,
        "new_time": chosen.appointment_time,
        "department": appt.department,
    }
    if language.lower() == "hindi":
        reply = (
            f"Main {chosen.appointment_date} ke available slots check kar liya hoon. "
            f"{chosen.appointment_date} ko {chosen.appointment_time} ka slot available hai. "
            f"Kya main aapki appointment reschedule kar doon?"
        )
        return reply, pending, ["Haan", "Nahi", "Dusra slot dikhao"]

    reply = (
        f"I checked our live schedule for {appt.department}. "
        f"{chosen.appointment_date} at {chosen.appointment_time} is available. "
        f"Would you like me to reschedule your appointment?"
    )
    return reply, pending, ["Yes", "No", "Talk to a nurse"]


def handle_confirm_reschedule(
    db: Session,
    patient: models.Patient,
    pending_action: Dict[str, Any],
    language: str,
) -> Tuple[str, bool, Optional[str]]:
    updated, err = reschedule_appointment(
        db,
        appointment_id=pending_action["appointment_id"],
        new_slot_id=pending_action.get("new_slot_id"),
        new_date=pending_action.get("new_date"),
        new_time=pending_action.get("new_time"),
        confirmed=True,
        reason="Confirmed by patient via AI Voice Assistant",
    )
    if err or not updated:
        if language.lower() == "hindi":
            return f"Maaf kijiye, appointment reschedule nahi ho paayi: {err}", False, None
        return f"Sorry, I could not reschedule your appointment: {err}", False, None

    action_taken = f"Rescheduled #{updated.id} to {updated.appointment_date} {updated.appointment_time} (DB verified)"
    if language.lower() == "hindi":
        reply = (
            f"Aapki appointment {updated.appointment_date} {updated.appointment_time} "
            f"ke liye successfully reschedule ho gayi hai."
        )
        return reply, True, action_taken

    reply = (
        f"Your {updated.department} appointment has been successfully rescheduled "
        f"to {updated.appointment_date} at {updated.appointment_time}."
    )
    return reply, True, action_taken


def handle_confirm_appointment(
    db: Session,
    patient: models.Patient,
    language: str,
) -> Tuple[str, bool, Optional[str]]:
    appt = get_primary_upcoming_appointment(db, patient.id)
    if not appt:
        if language.lower() == "hindi":
            return "Koi upcoming appointment nahi mili confirm karne ke liye.", False, None
        return "No upcoming appointment was found to confirm.", False, None

    appt.status = "Confirmed"
    db.commit()
    db.refresh(appt)
    log_audit(
        db,
        action="APPOINTMENT_CONFIRMED",
        description=f"Confirmed appointment #{appt.id} for {patient.full_name} ({appt.department}) on {appt.appointment_date} at {appt.appointment_time}.",
        patient_id=patient.id,
    )
    action_taken = f"Confirmed appointment #{appt.id}"
    if language.lower() == "hindi":
        return (
            f"Dhanyavaad! Aapki {appt.department} appointment {appt.appointment_date} {appt.appointment_time} confirm ho gayi hai.",
            True,
            action_taken,
        )
    return (
        f"Thank you! Your {appt.department} appointment on {appt.appointment_date} at {appt.appointment_time} is now confirmed.",
        True,
        action_taken,
    )


def handle_cancel_request(
    db: Session,
    patient: models.Patient,
    language: str,
) -> Tuple[str, Optional[Dict[str, Any]], list[str]]:
    appt = get_primary_upcoming_appointment(db, patient.id)
    if not appt:
        if language.lower() == "hindi":
            return "Mujhe aapki koi active appointment nahi mili.", None, []
        return "I could not find an active appointment to cancel.", None, []

    pending = {
        "type": "cancel",
        "appointment_id": appt.id,
        "department": appt.department,
        "date": appt.appointment_date,
        "time": appt.appointment_time,
    }
    if language.lower() == "hindi":
        return (
            f"Kya aap apni {appt.department} appointment ({appt.appointment_date}, {appt.appointment_time}) cancel karna chahti hain?",
            pending,
            ["Haan, cancel kar do", "Nahi, reschedule karo"],
        )
    return (
        f"Please confirm: would you like to cancel your {appt.department} appointment on {appt.appointment_date} at {appt.appointment_time}?",
        pending,
        ["Yes, cancel", "No, reschedule instead"],
    )


def handle_confirm_cancel(
    db: Session,
    patient: models.Patient,
    pending_action: Dict[str, Any],
    language: str,
) -> Tuple[str, bool, Optional[str]]:
    appt = db.query(models.Appointment).filter(models.Appointment.id == pending_action["appointment_id"]).first()
    if not appt:
        return "Appointment not found.", False, None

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
        action="APPOINTMENT_CANCELLED",
        description=f"Cancelled appointment #{appt.id} for {patient.full_name}. Slot released.",
        patient_id=patient.id,
    )
    action_taken = f"Cancelled appointment #{appt.id} and released slot"
    if language.lower() == "hindi":
        return "Aapki appointment cancel ho gayi hai aur slot release kar diya gaya hai.", True, action_taken
    return "Your appointment has been cancelled and the slot has been released.", True, action_taken

