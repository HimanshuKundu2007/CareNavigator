from typing import Tuple
from sqlalchemy.orm import Session
import models
from config import SAFETY_MESSAGE_EN, SAFETY_MESSAGE_HI
from services.appointment_service import create_care_ticket_dedup


def handle_human_escalation(
    db: Session,
    patient: models.Patient,
    patient_message: str,
    language: str,
    is_safety_alert: bool = False,
) -> Tuple[str, bool, str]:
    ticket_type = "Safety Alert" if is_safety_alert else "Human Escalation"
    priority = "Urgent" if is_safety_alert else "High"
    deadline = "Immediate (15 mins)" if is_safety_alert else "Today, 3:00 PM"
    assigned_staff = "Nurse Priya (Triage)" if is_safety_alert else "Nurse Anita (Patient Support)"
    dedup_key = f"{'safety' if is_safety_alert else 'escalation'}-{patient.id}"

    ticket, created = create_care_ticket_dedup(
        db,
        patient_id=patient.id,
        ticket_type=ticket_type,
        issue=(
            f"{'URGENT SYMPTOM/SAFETY ALERT' if is_safety_alert else 'Patient requested human staff assistance'}. "
            f"Message: \"{patient_message}\""
        ),
        assigned_staff=assigned_staff,
        deadline=deadline,
        priority=priority,
        dedup_key=dedup_key,
    )

    if is_safety_alert:
        reply = SAFETY_MESSAGE_HI if language.lower() == "hindi" else SAFETY_MESSAGE_EN
        return reply, created, f"Safety alert ticket #{ticket.id} ({'created' if created else 'already open'})"

    if language.lower() == "hindi":
        if created:
            reply = (
                f"Bilkul, maine aapke liye human staff follow-up ticket (#{ticket.id}) bana diya hai. "
                f"{assigned_staff} aapko jald hi sampark karengi."
            )
        else:
            reply = (
                f"Aapki staff assistance request pehle se hi open hai (Ticket #{ticket.id}). "
                f"{assigned_staff} jald hi aapse baat karengi."
            )
        return reply, created, f"Care ticket #{ticket.id} ({'created' if created else 'already open - duplicate prevented'})"

    if created:
        reply = (
            f"Certainly! I have created a care ticket (#{ticket.id}) for our staff. "
            f"{assigned_staff} will follow up with you shortly."
        )
    else:
        reply = (
            f"You already have an open assistance request (Ticket #{ticket.id}) assigned to {assigned_staff}. "
            "No duplicate ticket was created."
        )
    return reply, created, f"Care ticket #{ticket.id} ({'created' if created else 'already open - duplicate prevented'})"

