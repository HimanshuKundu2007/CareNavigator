"""
Real Multi-Node LangGraph Workflow for CareNavigator (Step 3).

Graph nodes:
  - intake            : whole-word safety/symptom check + Gemini intent classification
  - permission_check  : checks patient consent & opt-out status
  - appointment       : checks availability, confirms, reschedules, cancels
  - replan_slot       : automatically loops back when a requested slot was taken!
  - information       : queries ONLY the approved_instructions DB table (source + review_date)
  - reminder          : prepares reminders (honors opted_out)
  - verification      : handles "already visited" -> nurse verification ticket (never auto-completes)
  - escalation        : handles symptoms (exact fixed 108/112) & human assistance tickets

Every node records a trace row in `agent_traces`.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, TypedDict
from sqlalchemy.orm import Session

try:
    from langgraph.graph import END, StateGraph  # type: ignore

    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False

import models
from schemas import AssistantResponse, ConversationMessage
from services.appointment_service import (
    get_available_slots,
    get_primary_upcoming_appointment,
)
from services.audit_service import log_audit
import re
from services.auth_service import verify_secret
from services.gemini_service import is_gemini_configured, polish_reply_with_gemini
from services.trace_service import record_trace
from agents.intake_agent import run_intake_agent, _matches_any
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


class GraphState(TypedDict, total=False):
    conversation_id: int
    patient_id: int
    message: str
    language: str
    intent: str
    requested_day: Optional[str]
    requested_time: Optional[str]
    engine: str
    engine_notice: Optional[str]
    active_agent: str
    reply: str
    action_taken: Optional[str]
    appointment_updated: bool
    ticket_created: bool
    safety_alert: bool
    needs_replan: bool
    new_pending: Optional[Dict[str, Any]]
    suggested: List[str]
    pending: Optional[Dict[str, Any]]
    opted_out: bool
    consent_status: str
    messages: List[Dict[str, Any]]


GRAPH_NODES = [
    "intake",
    "permission_check",
    "appointment",
    "replan_slot",
    "information",
    "reminder",
    "verification",
    "escalation",
]


def _now_hm() -> str:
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
    conv.transcript = "\n".join(
        f"{m.get('role', 'system').upper()} ({m.get('agent', '')}): {m.get('text', '')}" for m in messages
    )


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


def get_orchestrator_info() -> Dict[str, Any]:
    return {
        "architecture": "LangGraph Multi-Node StateGraph with Re-Plan Loop & Tracing",
        "langgraph_installed": HAS_LANGGRAPH,
        "mode": "langgraph" if HAS_LANGGRAPH else "stategraph_compatible_runner",
        "nodes": GRAPH_NODES,
    }


def start_central_agent(db: Session, patient_id: int, language: str = "Hindi") -> AssistantResponse:
    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        raise ValueError("Patient not found")

    # Server-side Clinic PIN gate: never reveal patient name or appointment details before PIN verification
    if language.lower() == "hindi":
        greeting = (
            "Namaste! CareNavigator se aapka swagat hai. "
            "Kripya apni suraksha ke liye apna 4-digit Clinic PIN batayein."
        )
        suggestions = ["1234", "Staff se baat karni hai"]
    else:
        greeting = (
            "Hello! Welcome to CareNavigator. "
            "For your privacy, please share your 4-digit Clinic PIN before I access any appointment details."
        )
        suggestions = ["1234", "Talk to a nurse"]

    conv = models.Conversation(
        patient_id=patient.id,
        language=language,
        status="Active",
        active_agent="permission_check",
    )
    messages = [{
        "role": "assistant",
        "text": greeting,
        "agent": "permission_check",
        "timestamp": _now_hm(),
        "intent": "pin_verification",
        "action_taken": "Clinic PIN required before sharing/changing patient info",
    }]
    _save_messages(conv, messages)
    _save_pending(conv, {"type": "pin_verification"})
    db.add(conv)
    db.commit()
    db.refresh(conv)

    record_trace(
        db,
        node_name="permission_check",
        patient_id=patient.id,
        session_id=conv.id,
        intent="pin_verification",
        output_summary=f"Started session #{conv.id} awaiting Clinic PIN",
    )
    log_audit(
        db,
        action="CONVERSATION_STARTED",
        description=f"Started AI Assistant session #{conv.id} ({language}) awaiting Clinic PIN verification.",
        patient_id=patient.id,
    )

    engine = "gemini" if is_gemini_configured() else "local_workflow"
    return AssistantResponse(
        conversation_id=conv.id,
        reply=greeting,
        language=language,
        active_agent="permission_check",
        intent="pin_verification",
        engine=engine,
        engine_notice=None if engine == "gemini" else "Demo workflow mode (no GEMINI_API_KEY).",
        pending_action={"type": "pin_verification"},
        suggested_replies=suggestions,
        messages=[ConversationMessage(**m) for m in messages],
    )


def _lookup_approved_instruction(db: Session, message: str, language: str) -> Optional[models.ApprovedInstruction]:
    rows = db.query(models.ApprovedInstruction).filter(models.ApprovedInstruction.is_active.is_(True)).all()
    lower = message.lower()
    for row in rows:
        tokens = [row.topic, row.department, row.service_name]
        if _matches_any(lower, [t for t in tokens if t]):
            return row
    return None


def _build_nodes(db: Session, conv: models.Conversation, patient: models.Patient):
    appt = get_primary_upcoming_appointment(db, patient.id)
    appt_summary = (
        f"{appt.department} with {appt.doctor_name} on {appt.appointment_date} at {appt.appointment_time} (Status: {appt.status})"
        if appt
        else "No active appointment"
    )

    def node_intake(state: GraphState) -> GraphState:
        intake_res, engine, notice = run_intake_agent(
            message=state["message"],
            patient_name=patient.full_name,
            language=state["language"],
            appointment_summary=appt_summary,
            pending_action=state.get("pending"),
        )
        intent = intake_res.get("intent", "general")
        # Check if user is asking for approved OPD/service information
        if intent == "general" and _matches_any(
            state["message"].lower(),
            ["opd", "timing", "hours", "report", "fasting", "instruction", "service", "location", "where", "info", "details", "कब खुलता", "जानकारी"],
        ):
            intent = "information_query"

        record_trace(
            db,
            node_name="intake",
            patient_id=patient.id,
            session_id=conv.id,
            intent=intent,
            input_summary=state["message"],
            output_summary=f"engine={engine}, day={intake_res.get('requested_day')}, time={intake_res.get('requested_time')}",
        )
        return {
            **state,
            "intent": intent,
            "requested_day": intake_res.get("requested_day"),
            "requested_time": intake_res.get("requested_time"),
            "engine": engine,
            "engine_notice": notice,
            "active_agent": "intake",
        }

    def node_permission_check(state: GraphState) -> GraphState:
        record_trace(
            db,
            node_name="permission_check",
            patient_id=patient.id,
            session_id=conv.id,
            intent=state.get("intent"),
            output_summary=f"consent={patient.consent_status}, opted_out={patient.opted_out}",
        )
        return {
            **state,
            "opted_out": bool(patient.opted_out),
            "consent_status": patient.consent_status,
        }

    def node_escalation(state: GraphState) -> GraphState:
        is_safety = state.get("intent") == "safety_emergency"
        reply, ticket_created, action_taken = handle_human_escalation(
            db, patient, state["message"], state["language"], is_safety_alert=is_safety
        )
        conv.status = "Escalated"
        record_trace(
            db,
            node_name="escalation",
            patient_id=patient.id,
            session_id=conv.id,
            intent=state.get("intent"),
            output_summary=action_taken,
        )
        return {
            **state,
            "active_agent": "escalation",
            "reply": reply,
            "ticket_created": ticket_created,
            "safety_alert": is_safety,
            "action_taken": action_taken,
            "new_pending": None,
            "suggested": ["Staff se baat karni hai"] if state["language"].lower() == "hindi" else ["Talk to a nurse"],
        }

    def node_verification(state: GraphState) -> GraphState:
        reply, ticket_created, action_taken = handle_verification_agent(
            db, patient, state["message"], state["language"]
        )
        record_trace(
            db,
            node_name="verification",
            patient_id=patient.id,
            session_id=conv.id,
            intent=state.get("intent"),
            output_summary=action_taken,
        )
        return {
            **state,
            "active_agent": "verification",
            "reply": reply,
            "ticket_created": ticket_created,
            "action_taken": action_taken,
            "new_pending": None,
            "suggested": ["Staff se baat karni hai"] if state["language"].lower() == "hindi" else ["Talk to a nurse"],
        }

    def node_information(state: GraphState) -> GraphState:
        instr = _lookup_approved_instruction(db, state["message"], state["language"])
        lang_hi = state["language"].lower() == "hindi"
        if instr:
            content = instr.content_hi if lang_hi else instr.content_en
            reply = f"{content} (Source: {instr.source}, Reviewed: {instr.review_date})"
            action_taken = f"Served approved_instructions #{instr.id} ({instr.topic})"
        else:
            reply = (
                "Mere paas is vishay ke liye approved hospital instructions nahi hain. Kya main nursing staff se sampark kara doon?"
                if lang_hi
                else "I do not have an approved hospital instruction for that topic and will not guess. Would you like me to connect you with our nursing staff?"
            )
            action_taken = "No approved instruction matched (honest fallback)"
        record_trace(
            db,
            node_name="information",
            patient_id=patient.id,
            session_id=conv.id,
            intent=state.get("intent"),
            output_summary=action_taken,
        )
        return {
            **state,
            "active_agent": "information",
            "reply": reply,
            "action_taken": action_taken,
            "new_pending": None,
            "suggested": ["Talk to a nurse"] if not lang_hi else ["Staff se baat karni hai"],
        }

    def node_reminder(state: GraphState) -> GraphState:
        if state.get("opted_out"):
            reply = (
                "Aapne automated reminders se opt-out kiya hua hai, isliye maine koi reminder send nahi kiya."
                if state["language"].lower() == "hindi"
                else "You have opted out of automated reminders, so I have not queued a reminder."
            )
            action_taken = "Reminder blocked due to patient opt-out"
            new_pending = None
        else:
            reply, action_taken = handle_reminder_agent(db, patient, state["language"])
            new_pending = {"type": "confirm_appointment", "appointment_id": appt.id} if appt else None
        record_trace(
            db,
            node_name="reminder",
            patient_id=patient.id,
            session_id=conv.id,
            intent=state.get("intent"),
            output_summary=action_taken,
        )
        return {
            **state,
            "active_agent": "reminder",
            "reply": reply,
            "action_taken": action_taken,
            "new_pending": new_pending,
            "suggested": ["Haan", "Reschedule karna hai"] if state["language"].lower() == "hindi" else ["Yes", "Reschedule"],
        }

    def node_appointment(state: GraphState) -> GraphState:
        intent = state.get("intent", "general")
        pending = state.get("pending")
        lang = state["language"]
        lang_hi = lang.lower() == "hindi"
        reply = ""
        action_taken = None
        updated = False
        new_pending = None
        suggested: List[str] = []
        needs_replan = False

        if intent == "confirm_pending_action" and pending:
            ptype = pending.get("type")
            if ptype == "identity_check":
                if appt:
                    reply = (
                        f"Aapki {appt.department} appointment {appt.appointment_date} ko {appt.appointment_time} par scheduled hai. Kya aap appointment confirm karna chahengi?"
                        if lang_hi
                        else f"Your {appt.department} appointment is scheduled for {appt.appointment_date} at {appt.appointment_time}. Would you like to confirm this appointment?"
                    )
                    suggested = ["Haan", "Monday ko nahi aa sakti. Tuesday ko kar do."] if lang_hi else ["Yes", "Move it to Tuesday"]
                    new_pending = {"type": "confirm_appointment", "appointment_id": appt.id}
                else:
                    reply = "Koi upcoming appointment nahi mili." if lang_hi else "I could not find an upcoming appointment."
            elif ptype == "confirm_appointment":
                reply, updated, action_taken = handle_confirm_appointment(db, patient, lang)
            elif ptype == "reschedule":
                reply, updated, action_taken = handle_confirm_reschedule(db, patient, pending, lang)
                if not updated:
                    # Slot was taken right before confirmation -> trigger replan_slot loop!
                    needs_replan = True
                else:
                    conv.status = "Completed"
            elif ptype == "cancel":
                reply, updated, action_taken = handle_confirm_cancel(db, patient, pending, lang)
        elif intent == "reject_pending_action":
            reply = (
                "Theek hai, maine koi change nahi kiya hai. Kya aap kisi aur din ka slot check karna chahti hain?"
                if lang_hi
                else "Okay, I have not made any changes. Would you like to check another day or speak with a nurse?"
            )
            suggested = ["Tuesday ko check karo", "Staff se baat karni hai"] if lang_hi else ["Check Tuesday slots", "Talk to a nurse"]
        elif intent == "reschedule_request":
            reply, new_pending, suggested = handle_check_availability(
                db, patient, state.get("requested_day"), state.get("requested_time"), lang
            )
            action_taken = f"Checked live DB slots for {state.get('requested_day') or 'upcoming days'}"
        elif intent == "cancel_request":
            reply, new_pending, suggested = handle_cancel_request(db, patient, lang)
        elif intent in ("confirm_identity", "confirm_appointment", "confirm_identity_or_appt"):
            if appt:
                if intent == "confirm_identity" or (
                    intent == "confirm_identity_or_appt" and pending and pending.get("type") == "identity_check"
                ):
                    reply = (
                        f"Aapki {appt.department} appointment {appt.appointment_date} ko {appt.appointment_time} par scheduled hai. Kya aap appointment confirm karna chahengi?"
                        if lang_hi
                        else f"Your {appt.department} appointment is scheduled for {appt.appointment_date} at {appt.appointment_time}. Would you like to confirm this appointment?"
                    )
                    suggested = ["Haan", "Monday ko nahi aa sakti. Tuesday ko kar do."] if lang_hi else ["Yes", "Move it to Tuesday"]
                    new_pending = {"type": "confirm_appointment", "appointment_id": appt.id}
                else:
                    reply, updated, action_taken = handle_confirm_appointment(db, patient, lang)
            else:
                reply = "Koi upcoming appointment nahi mili." if lang_hi else "No upcoming appointment found."
        else:
            reply = (
                "Main aapki appointment confirm, reschedule, cancel, OPD info ya nurse follow-up mein madad kar sakta hoon. Kripya batayein?"
                if lang_hi
                else "I can help you confirm, reschedule, or cancel an appointment, check approved OPD info, or escalate to a nurse."
            )
            suggested = ["Monday ko nahi aa sakti. Tuesday ko kar do.", "Cardiology OPD info", "Staff se baat karni hai"]

        record_trace(
            db,
            node_name="appointment",
            patient_id=patient.id,
            session_id=conv.id,
            intent=intent,
            output_summary=f"updated={updated}, needs_replan={needs_replan}, action={action_taken}",
        )
        return {
            **state,
            "active_agent": "appointment",
            "reply": reply,
            "action_taken": action_taken,
            "appointment_updated": updated,
            "needs_replan": needs_replan,
            "new_pending": new_pending,
            "suggested": suggested,
        }

    def node_replan_slot(state: GraphState) -> GraphState:
        """Re-plans cleanly when a previously offered slot was taken before confirmation."""
        lang_hi = state["language"].lower() == "hindi"
        alt_slots = get_available_slots(db, department=appt.department) if appt else []
        if alt_slots:
            chosen = alt_slots[0]
            new_pending = {
                "type": "reschedule",
                "appointment_id": appt.id,
                "new_slot_id": chosen.id,
                "new_date": chosen.appointment_date,
                "new_time": chosen.appointment_time,
                "department": appt.department,
            }
            reply = (
                f"Woh slot abhi book ho gaya hai. Maine naya available slot check kiya: {chosen.appointment_date} {chosen.appointment_time} available hai. Kya main ispar reschedule kar doon?"
                if lang_hi
                else f"That slot was just taken. I re-checked our live schedule: {chosen.appointment_date} at {chosen.appointment_time} is available. Would you like me to reschedule to this slot instead?"
            )
            suggested = ["Haan", "Nahi"] if lang_hi else ["Yes", "No"]
            action_taken = f"Re-planned slot -> offered {chosen.appointment_date} {chosen.appointment_time}"
        else:
            new_pending = None
            reply = (
                "Woh slot book ho gaya hai aur abhi koi aur slot khali nahi hai. Kya main nursing team ko escalate kar doon?"
                if lang_hi
                else "That slot was just taken and no other open slots are currently available. Would you like me to escalate this to our nursing team?"
            )
            suggested = ["Staff se baat karni hai"] if lang_hi else ["Talk to a nurse"]
            action_taken = "Re-plan found no open slots"

        record_trace(
            db,
            node_name="replan_slot",
            patient_id=patient.id,
            session_id=conv.id,
            intent=state.get("intent"),
            output_summary=action_taken,
        )
        return {
            **state,
            "active_agent": "replan_slot",
            "reply": reply,
            "action_taken": action_taken,
            "needs_replan": False,
            "new_pending": new_pending,
            "suggested": suggested,
        }

    return node_intake, node_permission_check, node_escalation, node_verification, node_information, node_reminder, node_appointment, node_replan_slot


def _route_after_permission(state: GraphState) -> str:
    intent = state.get("intent", "general")
    if intent in ("safety_emergency", "human_escalation"):
        return "escalation"
    if intent == "already_visited":
        return "verification"
    if intent == "information_query":
        return "information"
    if intent == "reminder_query":
        return "reminder"
    return "appointment"


def _route_after_appointment(state: GraphState) -> str:
    if state.get("needs_replan"):
        return "replan_slot"
    return "end"


def run_central_agent(
    db: Session,
    conversation_id: int,
    patient_id: int,
    message: str,
    language: str = "Hindi",
) -> AssistantResponse:
    conv = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conv:
        raise ValueError("Conversation not found")
    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        raise ValueError("Patient not found")

    messages = _load_messages(conv)
    pending = _load_pending(conv)
    messages.append({
        "role": "patient",
        "text": message,
        "agent": "Patient",
        "timestamp": _now_hm(),
    })

    # Server-side Clinic PIN gate BEFORE sharing or modifying any patient information.
    # Safety/emergency symptoms ALWAYS bypass PIN and get fixed 108/112 + Urgent ticket.
    if pending and pending.get("type") == "pin_verification":
        from agents.intake_agent import _rule_based_intent
        safety_check = _rule_based_intent(message, None)
        if safety_check["intent"] == "safety_emergency":
            reply, ticket_created, action_taken = handle_human_escalation(
                db, patient, message, language, is_safety_alert=True
            )
            conv.status = "Escalated"
            record_trace(
                db,
                node_name="escalation",
                patient_id=patient.id,
                session_id=conv.id,
                intent="safety_emergency",
                output_summary=f"Emergency bypassed PIN gate: {action_taken}",
            )
            messages.append({
                "role": "assistant",
                "text": reply,
                "agent": "escalation",
                "timestamp": _now_hm(),
                "intent": "safety_emergency",
                "action_taken": action_taken,
            })
            conv.active_agent = "escalation"
            _save_messages(conv, messages)
            _save_pending(conv, {"type": "pin_verification"})
            db.commit()
            db.refresh(conv)
            return AssistantResponse(
                conversation_id=conv.id,
                reply=reply,
                language=language,
                active_agent="escalation",
                intent="safety_emergency",
                engine="gemini" if is_gemini_configured() else "local_workflow",
                action_taken=action_taken,
                ticket_created=ticket_created,
                safety_alert=True,
                pending_action={"type": "pin_verification"},
                suggested_replies=["Staff se baat karni hai"] if language.lower() == "hindi" else ["Talk to a nurse"],
                messages=[ConversationMessage(**m) for m in messages],
            )

        pin_match = re.search(r"\b(\d{4,6})\b", message.strip())
        candidate_pin = pin_match.group(1) if pin_match else message.strip()
        if not verify_secret(candidate_pin, patient.pin_hash):
            lang_hi = language.lower() == "hindi"
            reply = (
                "Clinic PIN verify nahi hua. Suraksha ke liye main koi appointment detail share ya change nahi kar sakta. Kripya sahi 4-digit Clinic PIN batayein."
                if lang_hi
                else "Clinic PIN verification failed. For your privacy, I cannot share or change any patient information yet. Please provide your valid 4-digit Clinic PIN."
            )
            record_trace(
                db,
                node_name="permission_check",
                patient_id=patient.id,
                session_id=conv.id,
                intent="pin_verification",
                output_summary="Invalid Clinic PIN — access denied",
                status="denied",
            )
            log_audit(
                db,
                action="CLINIC_PIN_FAILED",
                description=f"Voice/chat Clinic PIN failed on session #{conv.id}.",
                patient_id=patient.id,
            )
            messages.append({
                "role": "assistant",
                "text": reply,
                "agent": "permission_check",
                "timestamp": _now_hm(),
                "intent": "pin_verification",
                "action_taken": "Access denied — valid Clinic PIN required",
            })
            conv.active_agent = "permission_check"
            _save_messages(conv, messages)
            _save_pending(conv, {"type": "pin_verification"})
            db.commit()
            db.refresh(conv)
            return AssistantResponse(
                conversation_id=conv.id,
                reply=reply,
                language=language,
                active_agent="permission_check",
                intent="pin_verification",
                engine="gemini" if is_gemini_configured() else "local_workflow",
                action_taken="Access denied — valid Clinic PIN required",
                pending_action={"type": "pin_verification"},
                suggested_replies=["1234"],
                messages=[ConversationMessage(**m) for m in messages],
            )

        # PIN verified! Now greet patient by name and unlock the conversation
        lang_hi = language.lower() == "hindi"
        reply = (
            f"Dhanyavaad! Clinic PIN verify ho gaya. Kya main {patient.full_name} se baat kar raha hoon?"
            if lang_hi
            else f"Thank you! Your Clinic PIN is verified. Am I speaking with {patient.full_name}?"
        )
        record_trace(
            db,
            node_name="permission_check",
            patient_id=patient.id,
            session_id=conv.id,
            intent="pin_verified",
            output_summary="Clinic PIN verified — session unlocked",
        )
        log_audit(
            db,
            action="CLINIC_PIN_VERIFIED",
            description=f"Voice/chat Clinic PIN verified on session #{conv.id} for {patient.full_name}.",
            patient_id=patient.id,
        )
        messages.append({
            "role": "assistant",
            "text": reply,
            "agent": "permission_check",
            "timestamp": _now_hm(),
            "intent": "pin_verified",
            "action_taken": "Clinic PIN verified on server",
        })
        conv.active_agent = "permission_check"
        _save_messages(conv, messages)
        _save_pending(conv, {"type": "identity_check"})
        db.commit()
        db.refresh(conv)
        return AssistantResponse(
            conversation_id=conv.id,
            reply=reply,
            language=language,
            active_agent="permission_check",
            intent="pin_verified",
            engine="gemini" if is_gemini_configured() else "local_workflow",
            action_taken="Clinic PIN verified on server",
            pending_action={"type": "identity_check"},
            suggested_replies=(
                ["Haan", "Monday ko nahi aa sakti. Tuesday ko kar do.", "OPD timing batao"]
                if lang_hi
                else ["Yes", "I cannot come. Please reschedule to Tuesday.", "Cardiology OPD info"]
            ),
            messages=[ConversationMessage(**m) for m in messages],
        )

    initial_state: GraphState = {
        "conversation_id": conversation_id,
        "patient_id": patient_id,
        "message": message,
        "language": language,
        "pending": pending,
        "appointment_updated": False,
        "ticket_created": False,
        "safety_alert": False,
        "needs_replan": False,
        "suggested": [],
    }

    (
        node_intake,
        node_permission_check,
        node_escalation,
        node_verification,
        node_information,
        node_reminder,
        node_appointment,
        node_replan_slot,
    ) = _build_nodes(db, conv, patient)

    if HAS_LANGGRAPH:
        graph = StateGraph(GraphState)
        graph.add_node("intake", node_intake)
        graph.add_node("permission_check", node_permission_check)
        graph.add_node("escalation", node_escalation)
        graph.add_node("verification", node_verification)
        graph.add_node("information", node_information)
        graph.add_node("reminder", node_reminder)
        graph.add_node("appointment", node_appointment)
        graph.add_node("replan_slot", node_replan_slot)

        graph.set_entry_point("intake")
        graph.add_edge("intake", "permission_check")
        graph.add_conditional_edges(
            "permission_check",
            _route_after_permission,
            {
                "escalation": "escalation",
                "verification": "verification",
                "information": "information",
                "reminder": "reminder",
                "appointment": "appointment",
            },
        )
        graph.add_conditional_edges(
            "appointment",
            _route_after_appointment,
            {"replan_slot": "replan_slot", "end": END},
        )
        graph.add_edge("replan_slot", END)
        graph.add_edge("escalation", END)
        graph.add_edge("verification", END)
        graph.add_edge("information", END)
        graph.add_edge("reminder", END)

        compiled = graph.compile()
        result: GraphState = compiled.invoke(initial_state)
    else:
        st = node_intake(initial_state)
        st = node_permission_check(st)
        target = _route_after_permission(st)
        if target == "escalation":
            st = node_escalation(st)
        elif target == "verification":
            st = node_verification(st)
        elif target == "information":
            st = node_information(st)
        elif target == "reminder":
            st = node_reminder(st)
        else:
            st = node_appointment(st)
            if _route_after_appointment(st) == "replan_slot":
                st = node_replan_slot(st)
        result = st

    reply = result.get("reply", "")
    # Never polish fixed 108/112 safety message or approved instructions!
    if (
        result.get("engine") == "gemini"
        and not result.get("safety_alert")
        and result.get("active_agent") not in ("information", "escalation")
        and reply
    ):
        polished, err = polish_reply_with_gemini(
            base_reply=reply,
            patient_name=patient.full_name,
            language=language,
            context=f"Node: {result.get('active_agent')}, Action: {result.get('action_taken')}",
        )
        if polished and not err:
            reply = polished

    messages.append({
        "role": "assistant",
        "text": reply,
        "agent": result.get("active_agent", "intake"),
        "timestamp": _now_hm(),
        "intent": result.get("intent", "general"),
        "action_taken": result.get("action_taken"),
    })
    conv.active_agent = result.get("active_agent", "intake")
    conv.language = language
    _save_messages(conv, messages)
    _save_pending(conv, result.get("new_pending"))
    db.commit()
    db.refresh(conv)

    return AssistantResponse(
        conversation_id=conv.id,
        reply=reply,
        language=language,
        active_agent=result.get("active_agent", "intake"),
        intent=result.get("intent", "general"),
        engine=result.get("engine", "local_workflow"),
        engine_notice=result.get("engine_notice"),
        action_taken=result.get("action_taken"),
        appointment_updated=bool(result.get("appointment_updated")),
        ticket_created=bool(result.get("ticket_created")),
        safety_alert=bool(result.get("safety_alert")),
        pending_action=result.get("new_pending"),
        suggested_replies=result.get("suggested", []),
        messages=[ConversationMessage(**m) for m in messages],
    )
