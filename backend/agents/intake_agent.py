import re
from typing import Any, Dict, Optional, Tuple
from services.gemini_service import classify_with_gemini, is_gemini_configured

EMERGENCY_KEYWORDS = [
    "chest pain", "seene mein dard", "heart attack", "breathing", "saans",
    "unconscious", "behosh", "bleeding", "khoon", "emergency", "severe pain",
    "fever", "bukhar", "dizzy", "chakkar", "stroke", "ambulance", "vomit",
    "सीने में दर्द", "सांस", "बुखार", "बेहोश", "इमरजेंसी", "खून",
]

DAY_PATTERNS = {
    "Monday": ["monday", "mon", "somwar", "सोमवार"],
    "Tuesday": ["tuesday", "tue", "tues", "mangalwar", "मंगलवार"],
    "Wednesday": ["wednesday", "wed", "budhwar", "बुधवार"],
    "Thursday": ["thursday", "thu", "thur", "guruwar", "गुरुवार"],
    "Friday": ["friday", "fri", "shukrawar", "शुक्रवार"],
    "Saturday": ["saturday", "sat", "shaniwar", "शनिवार"],
}

YES_WORDS = {
    "yes", "haan", "ha", "han", "ji", "ji haan", "ok", "okay", "sure",
    "confirm", "theek hai", "thik hai", "kar do", "kardo", "bilkul",
    "go ahead", "please do", "yes please", "haan ji", "हां", "हाँ", "जी", "ठीक है", "कर दो",
}

NO_WORDS = {
    "no", "nahi", "na", "nahin", "mat karo", "cancel that", "rehne do", "नहीं", "ना",
}


def detect_day(text: str) -> Optional[str]:
    """Return the most relevant (last mentioned) day in the message, so
    'Monday ko nahi aa sakti. Tuesday ko kar do.' resolves to 'Tuesday'."""
    lower = text.lower()
    best_day: Optional[str] = None
    best_pos = -1
    for day, aliases in DAY_PATTERNS.items():
        for alias in aliases:
            pos = lower.rfind(alias)
            if pos > best_pos:
                best_pos = pos
                best_day = day
    return best_day


def detect_time(text: str) -> Optional[str]:
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)?\b", text.lower())
    if not match:
        return None
    hour = int(match.group(1))
    minute = match.group(2) or "00"
    meridiem = match.group(3)
    if hour < 1 or hour > 12:
        return None
    if not meridiem or meridiem == "baje":
        meridiem = "AM" if 8 <= hour <= 11 else "PM"
    else:
        meridiem = meridiem.upper()
    return f"{hour:02d}:{minute} {meridiem}"


def _rule_based_intent(
    message: str,
    pending_action: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    lower = message.lower().strip()
    cleaned = re.sub(r"[.,!?।]", "", lower).strip()

    # 1. Safety / medical emergency check ALWAYS runs first
    for kw in EMERGENCY_KEYWORDS:
        if kw in lower:
            return {
                "intent": "safety_emergency",
                "requested_day": None,
                "requested_time": None,
                "confidence": 0.99,
                "reason": f"Safety keyword detected: {kw}",
            }

    # 2. Already visited -> Verification Agent (never auto-complete)
    visited_phrases = [
        "already visited", "already came", "already went", "already done",
        "ho chuka", "ho gaya", "mil chuka", "mil chuki", "visit kar liya",
        "aa chuki", "aa chuka", "doctor se mil", "checkup ho gaya", "जा चुकी", "आ चुकी", "हो गया",
    ]
    if any(p in lower for p in visited_phrases):
        return {
            "intent": "already_visited",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.93,
            "reason": "Patient reports having already visited",
        }

    # 3. Human escalation -> Escalation Agent
    human_phrases = [
        "human", "nurse", "staff", "reception", "operator", "talk to someone",
        "speak to", "baat karni", "kisi se baat", "madad", "call back", "callback",
        "doctor se baat", "person", "नर्स", "स्टाफ", "बात करनी",
    ]
    if any(p in lower for p in human_phrases):
        return {
            "intent": "human_escalation",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.92,
            "reason": "Patient requested human staff assistance",
        }

    # 4. If there is a pending confirmation action, check yes/no with word boundaries
    if pending_action:
        day = detect_day(lower)
        has_negation = cleaned in NO_WORDS or bool(
            re.search(r"\b(no|nahi|nahin|can't|cannot|cant)\b", lower)
        ) or any(w in lower for w in ["mat karo", "rehne do", "नहीं"])
        if has_negation or (day and pending_action.get("type") != "reschedule"):
            if day or any(p in lower for p in ["reschedule", "change", "shift", "move", "badal", "aa sakti", "aa sakta", "come"]):
                return {
                    "intent": "reschedule_request",
                    "requested_day": day,
                    "requested_time": detect_time(lower),
                    "confidence": 0.94,
                    "reason": "Patient declined current option or requested another day",
                }
            return {
                "intent": "reject_pending_action",
                "requested_day": None,
                "requested_time": None,
                "confidence": 0.9,
                "reason": "Patient declined pending action",
            }
        has_yes = cleaned in YES_WORDS or bool(
            re.search(r"\b(yes|haan|han|ji|ok|okay|sure|confirm|kardo)\b", lower)
        ) or any(w in lower for w in ["kar do", "theek hai", "thik hai", "हाँ", "हां", "कर दो"])
        if has_yes:
            return {
                "intent": "confirm_pending_action",
                "requested_day": pending_action.get("new_date"),
                "requested_time": pending_action.get("new_time"),
                "confidence": 0.95,
                "reason": "Patient confirmed pending action",
            }

    # 5. Reschedule request
    requested_day = detect_day(lower)
    requested_time = detect_time(lower)
    reschedule_phrases = [
        "reschedule", "change", "shift", "move", "postpone", "another day",
        "nahi aa sakti", "nahi aa sakta", "can't make it", "cannot come",
        "cant come", "badal", "kar do", "slot", "available", "dusre din",
        "बदल", "नहीं आ सकती", "नहीं आ सकता",
    ]
    if any(p in lower for p in reschedule_phrases) or (requested_day and "confirm" not in lower):
        return {
            "intent": "reschedule_request",
            "requested_day": requested_day,
            "requested_time": requested_time,
            "confidence": 0.9,
            "reason": "Patient requested rescheduling or asked for availability",
        }

    # 6. Cancel request
    if any(p in lower for p in ["cancel", "radd", "nahi aana", "रद्द"]):
        return {
            "intent": "cancel_request",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.9,
            "reason": "Patient requested cancellation",
        }

    # 7. Reminder query
    if any(p in lower for p in ["reminder", "yaad", "kab hai", "when is", "details", "time kya"]):
        return {
            "intent": "reminder_query",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.85,
            "reason": "Patient asked about appointment details or reminder",
        }

    # 8. Simple affirmative (identity or appointment confirmation)
    if cleaned in YES_WORDS or any(w in cleaned for w in ["haan", "yes", "ji", "confirm", "aaunga", "aaungi", "हाँ", "हां"]):
        return {
            "intent": "confirm_identity_or_appt",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.88,
            "reason": "Patient gave an affirmative confirmation",
        }

    return {
        "intent": "general",
        "requested_day": requested_day,
        "requested_time": requested_time,
        "confidence": 0.6,
        "reason": "General message",
    }


def run_intake_agent(
    message: str,
    patient_name: str,
    language: str,
    appointment_summary: str,
    pending_action: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], str, Optional[str]]:
    """
    Returns (intent_result, engine_name, engine_notice).
    Always enforces safety keywords deterministically before calling Gemini.
    """
    local_result = _rule_based_intent(message, pending_action)
    if local_result["intent"] == "safety_emergency":
        return local_result, "gemini" if is_gemini_configured() else "local_workflow", None

    if is_gemini_configured():
        gemini_result, err = classify_with_gemini(
            message=message,
            patient_name=patient_name,
            language=language,
            appointment_summary=appointment_summary,
            pending_action=pending_action,
        )
        if gemini_result and not err:
            return gemini_result, "gemini", None
        return local_result, "local_workflow", f"Gemini fallback active: {err}"

    return (
        local_result,
        "local_workflow",
        "Demo workflow mode (no GEMINI_API_KEY configured in backend/.env).",
    )

