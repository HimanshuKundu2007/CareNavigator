"""
Smart Reminder & Overdue Ticket Escalation Scheduler using APScheduler.
Rules:
  - Never claims an SMS or phone reminder was delivered without provider confirmation.
  - Respects patient opt-out (opted_out=True skips reminders immediately).
  - Real deadlines: overdue open tickets are automatically escalated to supervisor.
  - NEVER auto-closes unresolved tickets.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from sqlalchemy.orm import Session
from database import SessionLocal
import models
from services.audit_service import log_audit

try:
    from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore

    HAS_APSCHEDULER = True
except ImportError:
    HAS_APSCHEDULER = False

_scheduler = None


def compute_deadline_at(priority: str, now: datetime | None = None) -> datetime:
    base = now or datetime.now(timezone.utc)
    p = (priority or "Medium").lower()
    if p == "urgent":
        return base + timedelta(minutes=15)
    if p == "high":
        return base + timedelta(hours=2)
    if p == "low":
        return base + timedelta(hours=48)
    return base + timedelta(hours=24)


def process_due_reminders(db: Session | None = None) -> int:
    owns_db = db is None
    session = db or SessionLocal()
    processed = 0
    try:
        now = datetime.now(timezone.utc)
        due = (
            session.query(models.Reminder)
            .filter(
                models.Reminder.status == "scheduled",
                models.Reminder.scheduled_for <= now,
            )
            .all()
        )
        for rem in due:
            patient = session.query(models.Patient).filter(models.Patient.id == rem.patient_id).first()
            if patient and patient.opted_out:
                rem.status = "skipped_opt_out"
                rem.delivery_note = "Skipped: patient has opted out of automated reminders."
            elif rem.channel == "in_app":
                rem.status = "sent"
                rem.sent_at = now
                rem.delivery_note = "Delivered to in-app notification feed by APScheduler."
            else:
                rem.status = "pending_provider"
                rem.delivery_note = (
                    f"Channel '{rem.channel}' requires a configured external provider "
                    "(Plivo/Exotel) before marking delivered."
                )
            processed += 1
            log_audit(
                session,
                action="REMINDER_PROCESSED",
                description=f"Reminder #{rem.id} ({rem.channel}) processed -> status '{rem.status}'.",
                patient_id=rem.patient_id,
            )
        if processed:
            session.commit()
    finally:
        if owns_db:
            session.close()
    return processed


def escalate_overdue_tickets(db: Session | None = None) -> int:
    """Escalate overdue open/in-progress tickets to supervisor.
    NEVER auto-closes any ticket.
    """
    owns_db = db is None
    session = db or SessionLocal()
    escalated = 0
    try:
        now = datetime.now(timezone.utc)
        candidates = (
            session.query(models.CareTicket)
            .filter(
                models.CareTicket.status.in_(["Open", "In Progress"]),
                models.CareTicket.escalated_to_supervisor.is_(False),
                models.CareTicket.deadline_at.isnot(None),
            )
            .all()
        )
        for t in candidates:
            dl = t.deadline_at
            if dl is None:
                continue
            if dl.tzinfo is None:
                dl = dl.replace(tzinfo=timezone.utc)
            if dl <= now:
                t.escalated_to_supervisor = True
                t.supervisor_escalated_at = now
                t.assigned_staff = "Supervisor (Auto-Escalated)"
                note = f"Auto-escalated to supervisor at {now.isoformat()} after passing deadline (never auto-closed)."
                t.notes = f"{t.notes} | {note}".strip(" |") if t.notes else note
                escalated += 1
                log_audit(
                    session,
                    action="SUPERVISOR_AUTO_ESCALATION",
                    description=f"Ticket #{t.id} overdue past {dl.isoformat()} -> escalated to supervisor. Status remains '{t.status}'.",
                    patient_id=t.patient_id,
                )
        if escalated:
            session.commit()
    finally:
        if owns_db:
            session.close()
    return escalated


def _scheduler_tick() -> None:
    process_due_reminders()
    escalate_overdue_tickets()


def start_scheduler() -> None:
    global _scheduler
    if not HAS_APSCHEDULER or _scheduler is not None:
        return
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(_scheduler_tick, "interval", seconds=60, id="carenavigator_scheduler")
    _scheduler.start()


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:
            pass
        _scheduler = None


def get_scheduler_status() -> Dict[str, Any]:
    return {
        "apscheduler_installed": HAS_APSCHEDULER,
        "running": bool(_scheduler and getattr(_scheduler, "running", False)),
        "mode": "apscheduler_background" if (HAS_APSCHEDULER and _scheduler) else "manual_and_api_trigger",
    }
