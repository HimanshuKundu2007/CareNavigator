from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard_overview(db: Session = Depends(get_db)):
    total_patients = db.query(models.Patient).filter(models.Patient.role == "patient").count()
    appointments = db.query(models.Appointment).all()
    tickets = db.query(models.CareTicket).all()
    calls = db.query(models.Call).all()
    reminders = db.query(models.Reminder).all()

    upcoming = [a for a in appointments if a.status not in ("Cancelled", "Completed")]
    completed = [a for a in appointments if a.status == "Completed"]
    confirmed = [a for a in appointments if a.status == "Confirmed"]
    pending_confirmations = [a for a in appointments if a.status in ("Pending", "Verification Pending")]
    reschedule_requests = [a for a in appointments if a.status in ("Reschedule Requested", "Rescheduled")]
    open_tickets = [t for t in tickets if t.status in ("Open", "In Progress")]
    incoming_calls = [c for c in calls if c.direction == "inbound"]
    outgoing_calls = [c for c in calls if c.direction == "outbound"]
    pending_reminders = [r for r in reminders if r.status in ("scheduled", "pending_provider")]

    status_counts: dict[str, int] = {}
    for a in appointments:
        status_counts[a.status] = status_counts.get(a.status, 0) + 1

    patient_map = {p.id: p for p in db.query(models.Patient).all()}

    recent_audit = (
        db.query(models.AuditLog)
        .order_by(models.AuditLog.id.desc())
        .limit(8)
        .all()
    )

    upcoming_list = [
        {
            "id": a.id,
            "patient_id": a.patient_id,
            "patient_name": patient_map[a.patient_id].full_name if a.patient_id in patient_map else f"Patient #{a.patient_id}",
            "doctor_name": a.doctor_name,
            "department": a.department,
            "appointment_date": a.appointment_date,
            "appointment_time": a.appointment_time,
            "status": a.status,
            "reminder_status": a.reminder_status,
        }
        for a in upcoming[:8]
    ]

    pending_followups = [
        {
            "id": t.id,
            "patient_id": t.patient_id,
            "patient_name": patient_map[t.patient_id].full_name if t.patient_id in patient_map else f"Patient #{t.patient_id}",
            "ticket_type": t.ticket_type,
            "issue": t.issue,
            "assigned_staff": t.assigned_staff,
            "deadline": t.deadline,
            "priority": t.priority,
            "status": t.status,
        }
        for t in open_tickets[:6]
    ]

    recent_activity = [
        {
            "id": log.id,
            "patient_id": log.patient_id,
            "patient_name": patient_map[log.patient_id].full_name if log.patient_id in patient_map else None,
            "action": log.action,
            "description": log.description,
            "created_at": log.created_at.isoformat(),
        }
        for log in recent_audit
    ]

    return {
        "metrics": {
            "total_patients": total_patients,
            "total_appointments": len(appointments),
            "upcoming_appointments": len(upcoming),
            "completed_appointments": len(completed),
            "confirmed_appointments": len(confirmed),
            "pending_confirmations": len(pending_confirmations),
            "rescheduling_requests": len(reschedule_requests),
            "open_care_tickets": len(open_tickets),
            "total_calls": len(calls),
            "incoming_calls": len(incoming_calls),
            "outgoing_calls": len(outgoing_calls),
            "pending_reminders": len(pending_reminders),
        },
        "status_breakdown": [
            {"status": k, "count": v} for k, v in status_counts.items()
        ],
        "upcoming_appointments": upcoming_list,
        "pending_followups": pending_followups,
        "recent_activity": recent_activity,
    }

