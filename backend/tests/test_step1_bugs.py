"""
Step 1 pytest suite — verifies bug fixes without touching live Supabase data:
  1. Gemini intent names match the router (confirm_identity, confirm_appointment, etc.)
  2. Whole-word matching only (English, Hinglish, Devanagari)
  3. Any symptom triggers exact fixed 108/112 safety message + staff Safety Alert ticket
  4. LiveKit is fully removed
"""

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from config import SAFETY_MESSAGE_EN, SAFETY_MESSAGE_HI
from database import Base
import models
from seed import seed_database
from agents.intake_agent import _rule_based_intent, detect_day, normalize_intent
from agents.workflow import process_message, start_conversation


@pytest.fixture()
def db_session(tmp_path):
    """Isolated temporary SQLite DB per test — never mutates live Supabase."""
    db_file = tmp_path / "test_step1.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_database(db)
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


# --- 1. Whole-word day detection ---
@pytest.mark.parametrize("text", [
    "I need to check my money and month bill",
    "She has great virtue and is my friend",
    "That will satisfy me on a sunny day",
    "Thank you doctor",
])
def test_detect_day_no_substring_false_positives(text):
    assert detect_day(text) is None


@pytest.mark.parametrize("text,expected", [
    ("Monday ko nahi aa sakti. Tuesday ko kar do.", "Tuesday"),
    ("Can we shift to Fri at 2 pm?", "Friday"),
    ("मंगलवार को कर दीजिए", "Tuesday"),
    ("Somwar ko nahi ho payega", "Monday"),
])
def test_detect_day_whole_words(text, expected):
    assert detect_day(text) == expected


# --- 2. Whole-word intent matching (no substring false positives) ---
@pytest.mark.parametrize("text", [
    "I am happy with my doctor",        # 'ha' inside happy
    "My booking looks good",            # 'ok' inside booking
    "Just checking",                    # 'ji' not present, generic
    "I called yesterday about billing", # 'yes' inside yesterday
])
def test_no_yes_substring_false_positive_with_pending(text):
    res = _rule_based_intent(text, pending_action={"type": "identity_check"})
    assert res["intent"] != "confirm_pending_action"


def test_normalize_intent_handles_gemini_names():
    assert normalize_intent("confirm_identity") == "confirm_identity"
    assert normalize_intent("confirm_appointment") == "confirm_appointment"
    assert normalize_intent("confirm") == "confirm_appointment"
    assert normalize_intent("unknown_weird_intent") == "general"


# --- 3. Gemini intent names match router in workflow.py ---
def test_gemini_confirm_identity_routes_properly(db_session):
    patil = db_session.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    start = start_conversation(db_session, patil.id, language="English")

    with patch("agents.intake_agent.is_gemini_configured", return_value=True), \
         patch("agents.intake_agent.classify_with_gemini", return_value=(
             {"intent": "confirm_identity", "requested_day": None, "requested_time": None, "confidence": 0.99, "reason": "Confirmed identity"},
             None,
         )), \
         patch("agents.workflow.polish_reply_with_gemini", return_value=(None, None)):
        resp = process_message(db_session, start.conversation_id, patil.id, "Speaking", language="English")

    assert resp.intent == "confirm_identity"
    assert resp.active_agent == "Appointment Agent"
    assert "Cardiology" in resp.reply


def test_gemini_confirm_appointment_updates_db(db_session):
    patil = db_session.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    start = start_conversation(db_session, patil.id, language="English")

    with patch("agents.intake_agent.is_gemini_configured", return_value=True), \
         patch("agents.intake_agent.classify_with_gemini", return_value=(
             {"intent": "confirm_appointment", "requested_day": None, "requested_time": None, "confidence": 0.99, "reason": "Confirmed appointment"},
             None,
         )), \
         patch("agents.workflow.polish_reply_with_gemini", return_value=(None, None)):
        resp = process_message(db_session, start.conversation_id, patil.id, "I confirm my visit", language="English")

    assert resp.intent == "confirm_appointment"
    assert resp.appointment_updated is True
    appt = db_session.query(models.Appointment).filter_by(patient_id=patil.id).first()
    assert appt.status == "Confirmed"


# --- 4. Any symptom gets exact fixed 108/112 message + staff ticket ---
@pytest.mark.parametrize("symptom_msg,lang,expected_msg", [
    ("I have a headache today", "English", SAFETY_MESSAGE_EN),
    ("I have severe chest pain", "English", SAFETY_MESSAGE_EN),
    ("Mujhe bukhar aur khansi hai", "Hindi", SAFETY_MESSAGE_HI),
    ("मुझे सीने में दर्द हो रहा है", "Hindi", SAFETY_MESSAGE_HI),
])
def test_symptom_triggers_fixed_108_112_and_ticket(db_session, symptom_msg, lang, expected_msg):
    patil = db_session.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    start = start_conversation(db_session, patil.id, language=lang)

    # Even if Gemini is configured, safety reply MUST remain exact & unpolished
    with patch("agents.intake_agent.is_gemini_configured", return_value=True), \
         patch("agents.workflow.polish_reply_with_gemini", side_effect=AssertionError("Must never polish safety message!")):
        resp = process_message(db_session, start.conversation_id, patil.id, symptom_msg, language=lang)

    assert resp.safety_alert is True
    assert resp.ticket_created is True
    assert resp.reply == expected_msg
    assert "108" in resp.reply and "112" in resp.reply

    ticket = db_session.query(models.CareTicket).filter_by(patient_id=patil.id, ticket_type="Safety Alert").first()
    assert ticket is not None
    assert ticket.priority == "Urgent"


# --- 5. LiveKit fully removed ---
def test_livekit_removed():
    assert not (BACKEND_DIR / "voice" / "livekit_agent.py").exists()
    assert not (BACKEND_DIR / "routes" / "voice.py").exists()
    assert not (BACKEND_DIR / "requirements-voice.txt").exists()
    from services.telephony import provider as prov
    assert not hasattr(prov, "LiveKitSIPProvider")
    from main import app
    paths = set(app.openapi().get("paths", {}).keys())
    assert "/api/voice/token" not in paths
    assert "/api/voice/status" not in paths
