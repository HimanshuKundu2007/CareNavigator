from typing import Optional, Tuple
from sqlalchemy.orm import Session
import models
from services.appointment_service import get_primary_upcoming_appointment
from services.audit_service import log_audit


def handle_reminder_agent(
    db: Session,
    patient: models.Patient,
    language: str,
) -> Tuple[str, Optional[str]]:
    appt = get_primary_upcoming_appointment(db, patient.id)
    if not appt:
        if language.lower() == "hindi":
            return "Aapki koi upcoming appointment scheduled nahi hai.", None
        return "You do not have any upcoming appointments scheduled.", None

    appt.reminder_status = "Sent"
    db.commit()
    log_audit(
        db,
        action="REMINDER_SENT",
        description=f"Prepared and sent reminder for appointment #{appt.id} ({appt.department}, {appt.appointment_date} {appt.appointment_time}).",
        patient_id=patient.id,
    )

    if language.lower() == "hindi":
        reply = (
            f"Reminder: Aapki {appt.department} appointment {appt.doctor_name} ke saath "
            f"{appt.appointment_date} ko {appt.appointment_time} par hai (Status: {appt.status}). "
            f"Kya aap confirm karna chahengi?"
        )
        return reply, f"Reminder recorded for #{appt.id}"

    reply = (
        f"Reminder: Your {appt.department} appointment with {appt.doctor_name} is scheduled for "
        f"{appt.appointment_date} at {appt.appointment_time} (Status: {appt.status}). "
        f"Would you like to confirm it?"
    )
    return reply, f"Reminder recorded for #{appt.id}"

