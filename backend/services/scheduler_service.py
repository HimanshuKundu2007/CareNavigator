"""
Smart Reminder Scheduler using APScheduler (when installed).
Honesty rule: Never claims an SMS or phone reminder was delivered unless the
configured external provider confirms delivery.
"""

from datetime import datetime, timezone
from typing import Dict, Any
from database import SessionLocal
import models
from services.audit_service import log_audit

try:
    from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore

    HAS_APSCHEDULER = True
except ImportError:
    HAS_APSCHEDULER = False

_scheduler = None


def process_due_reminders() -> int:
    """Checks for scheduled reminders whose scheduled_for <= now."""
    db = SessionLocal()
    processed = 0
    try:
        now = datetime.now(timezone.utc)
        due = (
            db.query(models.Reminder)
            .filter(
                models.Reminder.status == "scheduled",
                models.Reminder.scheduled_for <= now,
            )
            .all()
        )
        for rem in due:
            if rem.channel == "in_app":
                rem.status = "sent"
                rem.sent_at = now
                rem.delivery_note = "Delivered to in-app notification feed by APScheduler."
            else:
                # Do NOT claim SMS/phone delivered without a confirmed telecom provider
                rem.status = "pending_provider"
                rem.delivery_note = (
                    f"Channel '{rem.channel}' requires a configured external provider "
                    "(Plivo/Exotel/LiveKit SIP) before marking delivered."
                )
            processed += 1
            log_audit(
                db,
                action="REMINDER_PROCESSED",
                description=f"Reminder #{rem.id} ({rem.channel}) processed -> status '{rem.status}'.",
                patient_id=rem.patient_id,
            )
        if processed:
            db.commit()
    finally:
        db.close()
    return processed


def start_scheduler() -> None:
    global _scheduler
    if not HAS_APSCHEDULER or _scheduler is not None:
        return
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(process_due_reminders, "interval", seconds=60, id="carenavigator_reminders")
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

