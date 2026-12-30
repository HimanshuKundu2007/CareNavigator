import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
import models
from schemas import AssistantResponse, ConversationMessage
from services.appointment_service import get_primary_upcoming_appointment
from services.audit_service import log_audit
from services.gemini_service import is_gemini_configured, polish_reply_with_gemini
from agents.intake_agent import run_intake_agent
from agents.appointment_agent import (
    handle_cancel_request,
    handle_check_availability,
    handle_confirm_appointment,
    handle_confirm_cancel,
    handle_confirm_reschedule,
)
from agents.reminder_agent import handle_reminder_agent
from agents.verification_agent import handle_verification_agent
from agents.escalation_agent import handle_human_escalation


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M")


def _load_messages(conv: models.Conversation) -> List[Dict[str, Any]]:
    raw = conv.messages_json
    if isinstance(raw, list):
        return list(raw)
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, str):
            data = json.loads(data)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_messages(conv: models.Conversation, messages: List[Dict[str, Any]]) -> None:
    conv.messages_json = json.dumps(messages, ensure_ascii=False)
    lines = [f"{m.get('role', 'system').upper()} ({m.get('agent', '')}): {m.get('text', '')}" for m in messages]
    conv.transcript = "\n".join(lines)


def _load_pending(conv: models.Conversation) -> Optional[Dict[str, Any]]:
    raw = conv.pending_action_json
    if isinstance(raw, dict):
        return dict(raw)
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, str):
            data = json.loads(data)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _save_pending(conv: models.Conversation, pending: Optional[Dict[str, Any]]) -> None:
    conv.pending_action_json = json.dumps(pending, ensure_ascii=False) if pending else None


def start_conversation(db: Session, patient_id: int, language: str = "Hindi") -> AssistantResponse:
    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        raise ValueError("Patient not found")

    if language.lower() == "hindi":
        greeting = (
            f"Namaste! Main CareNavigator se bol raha hoon. Kya main {patient.full_name} se baat kar raha hoon?"
        )
        suggestions = ["Haan", "Monday ko nahi aa sakti. Tuesday ko kar do.", "Staff se baat karni hai"]
    else:
        greeting = (
            f"Hello! I am calling from CareNavigator. Am I speaking with {patient.full_name}?"
        )
        suggestions = ["Yes", "I cannot come. Please reschedule to Tuesday.", "Talk to a nurse"]

    conv = models.Conversation(
        patient_id=patient.id,
        language=language,
        status="Active",
        active_agent="Intake Agent",
    )
    messages = [
        {
            "role": "assistant",
            "text": greeting,
            "agent": "Intake Agent",
            "timestamp": _now_iso(),
            "intent": "greeting",
            "action_taken": "Conversation started",
        }
    ]
    _save_messages(conv, messages)
    _save_pending(conv, {"type": "identity_check"})
    db.add(conv)
    db.commit()
    db.refresh(conv)

    log_audit(
        db,
        action="CONVERSATION_STARTED",
        description=f"Started AI Voice Assistant session #{conv.id} with {patient.full_name} ({language}).",
        patient_id=patient.id,
    )

    engine = "gemini" if is_gemini_configured() else "local_workflow"
    notice = (
        None
        if engine == "gemini"
        else "Demo workflow mode (add GEMINI_API_KEY in backend/.env to enable live Gemini API)."
    )

    return AssistantResponse(
        conversation_id=conv.id,
        reply=greeting,
        language=language,
        active_agent="Intake Agent",
        intent="greeting",
        engine=engine,
        engine_notice=notice,
        pending_action={"type": "identity_check"},
        suggested_replies=suggestions,
        messages=[ConversationMessage(**m) for m in messages],
    )


def process_message(
    db: Session,
    conversation_id: int,
    patient_id: int,
    user_message: str,
    language: str = "Hindi",
) -> AssistantResponse:
    conv = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conv:
        raise ValueError("Conversation not found")

    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        raise ValueError("Patient not found")

    appt = get_primary_upcoming_appointment(db, patient.id)
    appt_summary = (
        f"{appt.department} with {appt.doctor_name} on {appt.appointment_date} at {appt.appointment_time} (Status: {appt.status})"
        if appt
        else "No active appointment"
    )

    messages = _load_messages(conv)
    pending = _load_pending(conv)

    # Record patient turn
    messages.append({
        "role": "patient",
        "text": user_message,
        "agent": "Patient",
        "timestamp": _now_iso(),
    })

    # 1. Intake Agent classifies intent
    intake_result, engine, engine_notice = run_intake_agent(
        message=user_message,
        patient_name=patient.full_name,
        language=language,
        appointment_summary=appt_summary,
        pending_action=pending,
    )
    intent = intake_result.get("intent", "general")
    requested_day = intake_result.get("requested_day")
    requested_time = intake_result.get("requested_time")

    active_agent = "Intake Agent"
    reply = ""
    action_taken: Optional[str] = None
    appointment_updated = False
    ticket_created = False
    safety_alert = False
    new_pending: Optional[Dict[str, Any]] = None
    suggested: List[str] = []

    # 2. Route to the specialized logical agent node
    if intent == "safety_emergency":
        active_agent = "Human Escalation Agent"
        safety_alert = True
        reply, ticket_created, action_taken = handle_human_escalation(
            db, patient, user_message, language, is_safety_alert=True
        )
        conv.status = "Escalated"
        suggested = ["Staff se baat karni hai"] if language.lower() == "hindi" else ["Talk to a nurse"]

    elif intent == "human_escalation":
        active_agent = "Human Escalation Agent"
        reply, ticket_created, action_taken = handle_human_escalation(
            db, patient, user_message, language, is_safety_alert=False
        )
        conv.status = "Escalated"
        suggested = []

    elif intent == "already_visited":
        active_agent = "Verification Agent"
        reply, ticket_created, action_taken = handle_verification_agent(
            db, patient, user_message, language
        )
        suggested = ["Staff se baat karni hai"] if language.lower() == "hindi" else ["Talk to a nurse"]

    elif intent == "confirm_pending_action" and pending:
        ptype = pending.get("type")
        if ptype == "identity_check":
            active_agent = "Appointment Agent"
            if appt:
                if language.lower() == "hindi":
                    reply = (
                        f"Aapki {appt.department} appointment {appt.appointment_date} ko "
                        f"{appt.appointment_time} par scheduled hai. Kya aap appointment confirm karna chahengi?"
                    )
                    suggested = ["Haan", "Monday ko nahi aa sakti. Tuesday ko kar do.", "Main already visit kar chuki hoon"]
                else:
                    reply = (
                        f"Your {appt.department} appointment is scheduled for {appt.appointment_date} "
                        f"at {appt.appointment_time}. Would you like to confirm this appointment?"
                    )
                    suggested = ["Yes", "I can't make Monday. Move it to Tuesday.", "I already visited"]
                new_pending = {"type": "confirm_appointment", "appointment_id": appt.id}
            else:
                reply = (
                    "Aapki koi upcoming appointment nahi mili."
                    if language.lower() == "hindi"
                    else "I could not find an upcoming appointment on your record."
                )
        elif ptype == "confirm_appointment":
            active_agent = "Appointment Agent"
            reply, appointment_updated, action_taken = handle_confirm_appointment(db, patient, language)
            suggested = ["Reminder bhejo"] if language.lower() == "hindi" else ["Send reminder"]
        elif ptype == "reschedule":
            active_agent = "Appointment Agent"
            reply, appointment_updated, action_taken = handle_confirm_reschedule(db, patient, pending, language)
            conv.status = "Completed" if appointment_updated else conv.status
            suggested = []
        elif ptype == "cancel":
            active_agent = "Appointment Agent"
            reply, appointment_updated, action_taken = handle_confirm_cancel(db, patient, pending, language)
            suggested = []
        else:
            reply, new_pending, suggested = handle_check_availability(db, patient, requested_day, requested_time, language)

    elif intent == "reject_pending_action":
        active_agent = "Appointment Agent"
        if language.lower() == "hindi":
            reply = "Theek hai, maine koi change nahi kiya hai. Kya aap kisi aur din ka slot check karna chahti hain ya nursing team se baat karna chahti hain?"
            suggested = ["Tuesday ko check karo", "Staff se baat karni hai"]
        else:
            reply = "Okay, I have not made any changes. Would you like to check another day or speak with our nursing team?"
            suggested = ["Check Tuesday slots", "Talk to a nurse"]

    elif intent == "reschedule_request":
        active_agent = "Appointment Agent"
        reply, new_pending, suggested = handle_check_availability(
            db, patient, requested_day, requested_time, language
        )
        action_taken = f"Checked live database slots for {requested_day or 'upcoming days'}"

    elif intent == "cancel_request":
        active_agent = "Appointment Agent"
        reply, new_pending, suggested = handle_cancel_request(db, patient, language)

    elif intent == "reminder_query":
        active_agent = "Reminder Agent"
        reply, action_taken = handle_reminder_agent(db, patient, language)
        if appt:
            new_pending = {"type": "confirm_appointment", "appointment_id": appt.id}
        suggested = ["Haan", "Reschedule karna hai"] if language.lower() == "hindi" else ["Yes", "Reschedule"]

    elif intent in ("confirm_identity", "confirm_appointment", "confirm_identity_or_appt"):
        active_agent = "Appointment Agent"
        if appt:
            if intent == "confirm_identity" or (
                intent == "confirm_identity_or_appt" and pending and pending.get("type") == "identity_check"
            ):
                if language.lower() == "hindi":
                    reply = (
                        f"Aapki {appt.department} appointment {appt.appointment_date} ko "
                        f"{appt.appointment_time} par scheduled hai. Kya aap appointment confirm karna chahengi?"
                    )
                    suggested = ["Haan", "Monday ko nahi aa sakti. Tuesday ko kar do."]
                else:
                    reply = (
                        f"Your {appt.department} appointment is scheduled for {appt.appointment_date} "
                        f"at {appt.appointment_time}. Would you like to confirm this appointment?"
                    )
                    suggested = ["Yes", "Move it to Tuesday"]
                new_pending = {"type": "confirm_appointment", "appointment_id": appt.id}
            else:
                reply, appointment_updated, action_taken = handle_confirm_appointment(db, patient, language)
        else:
            reply = "No upcoming appointment found." if language.lower() != "hindi" else "Koi upcoming appointment nahi mili."

    else:
        active_agent = "Intake Agent"
        if language.lower() == "hindi":
            reply = (
                "Main aapki appointment confirm, reschedule, cancel ya nurse follow-up mein madad kar sakta hoon. "
                "Kripya batayein aap kya karna chahengi?"
            )
            suggested = ["Monday ko nahi aa sakti. Tuesday ko kar do.", "Main already visit kar chuki hoon", "Staff se baat karni hai"]
        else:
            reply = (
                "I can help you confirm, reschedule, or cancel your appointment, or connect you with our nursing team. "
                "How would you like to proceed?"
            )
            suggested = ["Reschedule to Tuesday", "I already visited", "Talk to a nurse"]

    # Optional Gemini natural phrasing polish (only if key is configured and no safety alert)
    if engine == "gemini" and not safety_alert and reply:
        polished, err = polish_reply_with_gemini(
            base_reply=reply,
            patient_name=patient.full_name,
            language=language,
            context=f"Active agent: {active_agent}, Action taken: {action_taken}",
        )
        if polished and not err:
            reply = polished

    messages.append({
        "role": "assistant",
        "text": reply,
        "agent": active_agent,
        "timestamp": _now_iso(),
        "intent": intent,
        "action_taken": action_taken,
    })

    conv.active_agent = active_agent
    conv.language = language
    _save_messages(conv, messages)
    _save_pending(conv, new_pending)
    db.commit()
    db.refresh(conv)

    return AssistantResponse(
        conversation_id=conv.id,
        reply=reply,
        language=language,
        active_agent=active_agent,
        intent=intent,
        engine=engine,
        engine_notice=engine_notice,
        action_taken=action_taken,
        appointment_updated=appointment_updated,
        ticket_created=ticket_created,
        safety_alert=safety_alert,
        pending_action=new_pending,
        suggested_replies=suggested,
        messages=[ConversationMessage(**m) for m in messages],
    )

