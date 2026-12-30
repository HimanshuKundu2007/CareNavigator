import re
from typing import Any, Dict, Optional, Tuple
from services.gemini_service import classify_with_gemini, is_gemini_configured

# Canonical intents handled explicitly by the CareNavigator router
VALID_INTENTS = {
    "confirm_identity",
    "confirm_appointment",
    "confirm_identity_or_appt",
    "reschedule_request",
    "cancel_request",
    "already_visited",
    "human_escalation",
    "confirm_pending_action",
    "reject_pending_action",
    "reminder_query",
    "safety_emergency",
    "general",
}

# Comprehensive symptom & emergency terms (English, Hinglish, Devanagari)
# ANY match triggers the fixed 108/112 safety message + staff Safety Alert ticket.
EMERGENCY_KEYWORDS = [
    # English symptoms & emergencies
    "chest pain", "heart attack", "shortness of breath", "difficulty breathing",
    "breathing", "breathless", "unconscious", "fainted", "fainting",
    "bleeding", "blood", "emergency", "severe pain", "pain", "ache",
    "fever", "high temperature", "dizzy", "dizziness", "stroke", "ambulance",
    "vomit", "vomiting", "nausea", "cough", "coughing", "headache",
    "swelling", "rash", "diarrhea", "loose motion", "palpitation", "palpitations",
    "seizure", "paralysis", "choking", "burn", "injury", "accident", "weakness",
    "cold", "sore throat", "stomach pain", "back pain", "symptom", "symptoms",
    # Hinglish
    "seene mein dard", "dard", "saans", "behosh", "chakkar", "khoon",
    "bukhar", "ulti", "khansi", "sir dard", "pet dard", "sujan", "ghabrahat",
    "kamzori", "jukham", "tabiyat kharab",
    # Devanagari
    "सीने में दर्द", "दर्द", "सांस", "बेहोश", "चक्कर", "खून", "बुखार",
    "उल्टी", "खांसी", "सिर दर्द", "पेट दर्द", "इमरजेंसी", "सूजन", "घबराहट",
]

DAY_PATTERNS = {
    "Monday": ["monday", "mon", "somwar", "सोमवार"],
    "Tuesday": ["tuesday", "tue", "tues", "mangalwar", "मंगलवार"],
    "Wednesday": ["wednesday", "wed", "budhwar", "बुधवार"],
    "Thursday": ["thursday", "thu", "thur", "thurs", "guruwar", "गुरुवार"],
    "Friday": ["friday", "fri", "shukrawar", "शुक्रवार"],
    "Saturday": ["saturday", "sat", "shaniwar", "शनिवार"],
    "Sunday": ["sunday", "sun", "raviwar", "रविवार"],
}

YES_WORDS = [
    "yes", "haan", "ha", "han", "ji", "ji haan", "ok", "okay", "sure",
    "confirm", "confirmed", "theek hai", "thik hai", "kar do", "kardo",
    "bilkul", "go ahead", "please do", "yes please", "haan ji",
    "हां", "हाँ", "जी", "ठीक है", "कर दो",
]

NO_WORDS = [
    "no", "nahi", "na", "nahin", "mat karo", "cancel that", "rehne do",
    "can't", "cannot", "cant", "नहीं", "ना",
]


def _make_whole_word_pattern(phrase: str) -> re.Pattern[str]:
    """Build a Unicode-safe whole-word / whole-phrase regex.
    Uses (?<!\\w)...(?!\\w) for ASCII and whitespace/punctuation boundaries for Devanagari.
    """
    escaped = re.escape(phrase.strip().lower())
    if re.search(r"[\u0900-\u097F]", phrase):
        # Devanagari matras are not always treated as \w in Python regex
        return re.compile(rf"(?:^|[\s,.;:!?।\"'()\-]){escaped}(?:$|[\s,.;:!?।\"'()\-])", re.IGNORECASE)
    return re.compile(rf"(?<!\w){escaped}(?!\w)", re.IGNORECASE)


def _matches_any(text: str, phrases: list[str]) -> Optional[str]:
    """Return the first matched phrase using whole-word boundaries, else None."""
    lower = text.lower()
    for phrase in phrases:
        if _make_whole_word_pattern(phrase).search(lower):
            return phrase
    return None


def normalize_intent(raw_intent: Optional[str]) -> str:
    """Ensure Gemini / rule-based intents always map to canonical router intent names."""
    if not raw_intent:
        return "general"
    cleaned = raw_intent.strip().lower()
    if cleaned in VALID_INTENTS:
        return cleaned
    aliases = {
        "confirm": "confirm_appointment",
        "confirmation": "confirm_appointment",
        "confirm_identity_or_appointment": "confirm_identity_or_appt",
        "reschedule": "reschedule_request",
        "cancel": "cancel_request",
        "visited": "already_visited",
        "escalate": "human_escalation",
        "human": "human_escalation",
        "safety": "safety_emergency",
        "emergency": "safety_emergency",
        "symptom": "safety_emergency",
        "reminder": "reminder_query",
    }
    return aliases.get(cleaned, "general")


def detect_day(text: str) -> Optional[str]:
    """Return the last mentioned whole-word day name in the message, so
    'Monday ko nahi aa sakti. Tuesday ko kar do.' resolves to 'Tuesday'
    while 'money', 'month', 'virtue', 'friend', 'satisfy' return None.
    """
    lower = text.lower()
    best_day: Optional[str] = None
    best_pos = -1
    for day, aliases in DAY_PATTERNS.items():
        for alias in aliases:
            pattern = _make_whole_word_pattern(alias)
            for m in pattern.finditer(lower):
                if m.start() > best_pos:
                    best_pos = m.start()
                    best_day = day
    return best_day


def detect_time(text: str) -> Optional[str]:
    match = re.search(r"(?<!\w)(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)?(?!\w)", text.lower())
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

    # 1. Safety / symptom / medical emergency check ALWAYS runs first (whole-word)
    matched_kw = _matches_any(lower, EMERGENCY_KEYWORDS)
    if matched_kw:
        return {
            "intent": "safety_emergency",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.99,
            "reason": f"Symptom/safety keyword detected: {matched_kw}",
        }

    # 2. Already visited -> Verification Agent (never auto-complete)
    visited_phrases = [
        "already visited", "already came", "already went", "already done",
        "ho chuka", "ho gaya", "mil chuka", "mil chuki", "visit kar liya",
        "aa chuki", "aa chuka", "doctor se mil", "checkup ho gaya",
        "जा चुकी", "आ चुकी", "हो गया",
    ]
    if _matches_any(lower, visited_phrases):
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
    if _matches_any(lower, human_phrases):
        return {
            "intent": "human_escalation",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.92,
            "reason": "Patient requested human staff assistance",
        }

    # 4. If there is a pending confirmation action, check yes/no (whole-word)
    if pending_action:
        day = detect_day(lower)
        has_negation = (cleaned in NO_WORDS) or bool(_matches_any(lower, NO_WORDS))
        if has_negation or (day and pending_action.get("type") != "reschedule"):
            if day or _matches_any(lower, [
                "reschedule", "change", "shift", "move", "badal",
                "aa sakti", "aa sakta", "come",
            ]):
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
        has_yes = (cleaned in YES_WORDS) or bool(_matches_any(lower, YES_WORDS))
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
    if _matches_any(lower, reschedule_phrases) or (requested_day and not _matches_any(lower, ["confirm", "confirmed"])):
        return {
            "intent": "reschedule_request",
            "requested_day": requested_day,
            "requested_time": requested_time,
            "confidence": 0.9,
            "reason": "Patient requested rescheduling or asked for availability",
        }

    # 6. Cancel request
    if _matches_any(lower, ["cancel", "radd", "nahi aana", "रद्द"]):
        return {
            "intent": "cancel_request",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.9,
            "reason": "Patient requested cancellation",
        }

    # 7. Reminder query
    if _matches_any(lower, ["reminder", "yaad", "kab hai", "when is", "details", "time kya"]):
        return {
            "intent": "reminder_query",
            "requested_day": None,
            "requested_time": None,
            "confidence": 0.85,
            "reason": "Patient asked about appointment details or reminder",
        }

    # 8. Simple affirmative (whole-word only)
    if (cleaned in YES_WORDS) or bool(_matches_any(lower, YES_WORDS)):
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
    Always enforces whole-word symptom/emergency keywords deterministically before calling Gemini.
    Normalizes Gemini's intent name to guarantee router match.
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
            gemini_result["intent"] = normalize_intent(gemini_result.get("intent"))
            return gemini_result, "gemini", None
        return local_result, "local_workflow", f"Gemini fallback active: {err}"

    return (
        local_result,
        "local_workflow",
        "Demo workflow mode (no GEMINI_API_KEY configured in backend/.env).",
    )
