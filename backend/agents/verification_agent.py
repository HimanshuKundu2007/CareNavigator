from typing import Tuple
from sqlalchemy.orm import Session
import models
from services.appointment_service import (
    create_care_ticket_dedup,
    get_primary_upcoming_appointment,
)


def handle_verification_agent(
    db: Session,
    patient: models.Patient,
    patient_message: str,
    language: str,
) -> Tuple[str, bool, str]:
    """
    Never automatically marks a visit Completed.
    Always creates a Nurse Verification task for manual review.
    """
    appt = get_primary_upcoming_appointment(db, patient.id)
    appt_info = (
        f" ({appt.department} on {appt.appointment_date} at {appt.appointment_time})"
        if appt
        else ""
    )
    if appt and appt.status not in ["Completed", "Cancelled"]:
        appt.status = "Verification Pending"
        db.commit()

    dedup_key = f"visit-verify-{patient.id}-{appt.id if appt else 'none'}"
    ticket, created = create_care_ticket_dedup(
        db,
        patient_id=patient.id,
        ticket_type="Visit Verification",
        issue=f"Patient reports they have already visited{appt_info}. Manual nurse verification required. Message: \"{patient_message}\"",
        assigned_staff="Nurse Meera (Verification)",
        deadline="Today, 6:00 PM",
        priority="Medium",
        dedup_key=dedup_key,
    )

    if language.lower() == "hindi":
        if created:
            reply = (
                "Batane ke liye dhanyavaad! Main isse automatically complete mark nahi kar sakta, "
                "isliye maine hamari nurse ke liye verification task bana diya hai. "
                f"(Ticket #{ticket.id}). Woh records check karke update kar dengi."
            )
        else:
            reply = (
                f"Aapki visit verification request pehle se hi nursing team ke paas open hai (Ticket #{ticket.id}). "
                "Hamari nurse jald hi isse verify karengi."
            )
        return reply, created, f"Visit verification ticket #{ticket.id} ({'created' if created else 'already open - duplicate prevented'})"

    if created:
        reply = (
            "Thank you for letting us know! I cannot automatically mark a visit as completed, "
            f"so I have created a verification task (Ticket #{ticket.id}) for our nursing team to verify your visit manually."
        )
    else:
        reply = (
            f"A visit verification ticket (#{ticket.id}) is already open with our nursing team. "
            "No duplicate task was created."
        )
    return reply, created, f"Visit verification ticket #{ticket.id} ({'created' if created else 'already open - duplicate prevented'})"

