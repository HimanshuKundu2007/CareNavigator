import json
import re
from typing import Any, Dict, Optional, Tuple
from config import get_gemini_api_key, get_gemini_model

SYSTEM_INSTRUCTION = """You are CareNavigator, a polite, empathetic administrative healthcare appointment follow-up assistant for a hospital demo.
Rules:
1. You ONLY help with administrative tasks: confirming appointments, checking availability, rescheduling, cancellations, reminders, visit verification requests, and escalating to human nursing staff.
2. NEVER provide medical diagnosis, prescribe medication, or recommend treatments.
3. If the patient mentions symptoms (chest pain, fever, bleeding, breathing difficulty, dizziness, emergency, etc.), flag safety_alert=true.
4. Reply concisely in the patient's preferred language (Hindi in clean Roman/Hinglish or natural Hindi, or English). Keep responses voice-friendly (1-3 short sentences).
5. Never claim an appointment was changed unless the backend has actually performed and verified it.
6. Return ONLY valid JSON matching the requested schema.
"""


def is_gemini_configured() -> bool:
    return bool(get_gemini_api_key())


def classify_with_gemini(
    message: str,
    patient_name: str,
    language: str,
    appointment_summary: str,
    pending_action: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Calls Google Gemini API via google-genai SDK to classify patient intent and extract parameters.
    Returns (parsed_dict, error_message).
    """
    api_key = get_gemini_api_key()
    if not api_key:
        return None, None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        model_name = get_gemini_model()

        prompt = f"""Analyze this patient message for an administrative appointment follow-up call.
Patient: {patient_name}
Preferred Language: {language}
Current Appointment: {appointment_summary}
Pending Confirmation Action: {json.dumps(pending_action) if pending_action else "None"}
Patient Message: "{message}"

Return JSON with these exact keys:
- "intent": one of ["confirm_identity", "confirm_appointment", "reschedule_request", "cancel_request", "already_visited", "human_escalation", "confirm_pending_action", "reject_pending_action", "reminder_query", "safety_emergency", "general"]
- "requested_day": day name in English (e.g. "Tuesday", "Monday") or null
- "requested_time": time string (e.g. "11:00 AM") or null
- "confidence": float 0 to 1
- "reason": short summary
"""
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        raw = (response.text or "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        data = json.loads(raw)
        if isinstance(data, dict) and "intent" in data:
            return data, None
        return None, "Gemini returned unexpected JSON format."
    except Exception as exc:
        return None, f"Gemini API error: {exc}"


VOICE_REPLY_SYSTEM_INSTRUCTION = """You are CareNavigator, a polite, empathetic administrative healthcare appointment follow-up assistant.
Rules:
1. Return ONLY plain spoken text (1-2 short sentences). NEVER return JSON, markdown code fences, braces, or metadata keys.
2. NEVER provide medical diagnosis, prescribe medication, or recommend treatments.
3. Preserve exact dates, times, doctor names, and statuses from the verified facts.
4. If language is Hindi, reply in natural Romanized Hinglish easy for speech synthesis. If English, reply in clear polite English.
"""


def polish_reply_with_gemini(
    base_reply: str,
    patient_name: str,
    language: str,
    context: str,
) -> Tuple[Optional[str], Optional[str]]:
    """Optionally polish an already-verified backend reply for natural plain-text voice output."""
    api_key = get_gemini_api_key()
    if not api_key:
        return None, None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        model_name = get_gemini_model()

        prompt = (
            f"Rewrite this verified hospital administrative response so it sounds natural, warm, and concise when spoken aloud.\n"
            f"Patient: {patient_name}\n"
            f"Language: {language}\n"
            f"Context: {context}\n"
            f"Verified facts you MUST preserve exactly (do not invent or alter dates, times, or statuses): {base_reply}\n"
            f"Return ONLY the plain spoken reply text (no JSON, no code blocks, no quotes)."
        )
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=VOICE_REPLY_SYSTEM_INSTRUCTION,
                temperature=0.3,
            ),
        )
        text = (response.text or "").strip()
        # Defensive cleanup: strip accidental markdown fences or JSON wrappers
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
        if text.startswith("{") and text.endswith("}"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    text = str(parsed.get("response") or parsed.get("reply") or parsed.get("text") or base_reply).strip()
            except Exception:
                text = base_reply
        text = text.strip('"').strip()
        return (text or base_reply), None
    except Exception as exc:
        return None, f"Gemini API error: {exc}"

