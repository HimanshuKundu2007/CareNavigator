"""
Comprehensive pytest suite covering Steps 2–10:
  - Step 2: Unique request_id idempotency on bookings + agent_traces
  - Step 3: Real LangGraph multi-node graph + slot-taken replan_slot loop
  - Step 4: Clinic PIN, consent, opt-out blocking, staff JWT login + RBAC (401/403)
  - Step 5: Approved instructions table (source + review_date) + service finder
  - Step 6: Real deadline_at + automatic supervisor escalation (never auto-closes)
  - Step 7: Cancelled-session per-patient rebooking confirmation
  - Step 9: Honest Whisper STT status / 503 fallback when not installed
  - Step 10: Plivo + Pipecat + Sarvam status + opt-out blocking on outbound calls
"""

from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from database import Base, get_db
from main import app
import models
from seed import seed_database
from agents.central_agent import get_orchestrator_info, run_central_agent, start_central_agent
from services.appointment_service import (
    cancel_doctor_session,
    confirm_rebook_appointment,
    create_appointment,
    create_care_ticket_dedup,
)
from services.scheduler_service import escalate_overdue_tickets


@pytest.fixture()
def test_env(tmp_path):
    db_file = tmp_path / "test_all_steps.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    SessionTest = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    db = SessionTest()
    seed_database(db)

    def override_get_db():
        s = SessionTest()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        yield db, client
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


# --- Step 2: Unique request_id idempotency ---
def test_step2_booking_request_id_idempotent(test_env):
    db, _ = test_env
    patil = db.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    a1, e1 = create_appointment(
        db, patil.id, "Dr. Mehta", "Cardiology", "Tuesday", "11:00 AM", request_id="req-unique-123"
    )
    a2, e2 = create_appointment(
        db, patil.id, "Dr. Mehta", "Cardiology", "Tuesday", "11:00 AM", request_id="req-unique-123"
    )
    assert e1 is None and e2 is None
    assert a1.id == a2.id
    assert db.query(models.Appointment).filter_by(request_id="req-unique-123").count() == 1


# --- Step 3: Real LangGraph multi-node graph + replan_slot loop + traces ---
def test_step3_real_langgraph_nodes_and_replan(test_env):
    db, _ = test_env
    info = get_orchestrator_info()
    assert info["langgraph_installed"] is True
    assert "replan_slot" in info["nodes"]
    assert "permission_check" in info["nodes"]
    assert "information" in info["nodes"]

    patil = db.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    start = start_central_agent(db, patil.id, language="English")
    # Verify Clinic PIN on server before sharing/changing appointment info
    pin_resp = run_central_agent(db, start.conversation_id, patil.id, "1234", language="English")
    assert pin_resp.intent == "pin_verified"
    r1 = run_central_agent(db, start.conversation_id, patil.id, "Move to Tuesday please", language="English")
    assert r1.pending_action["type"] == "reschedule"
    offered_slot_id = r1.pending_action["new_slot_id"]

    # Simulate another patient grabbing that slot right before confirmation!
    slot = db.query(models.AppointmentSlot).filter_by(id=offered_slot_id).first()
    slot.is_available = False
    db.commit()

    r2 = run_central_agent(db, start.conversation_id, patil.id, "Yes", language="English")
    assert r2.active_agent == "replan_slot"
    assert r2.appointment_updated is False
    assert "just taken" in r2.reply.lower()

    trace_nodes = {t.node_name for t in db.query(models.AgentTrace).filter_by(session_id=start.conversation_id).all()}
    assert {"intake", "permission_check", "appointment", "replan_slot"}.issubset(trace_nodes)


# --- Step 4: Clinic PIN, opt-out, staff login with RBAC ---
def test_step4_pin_opt_out_and_rbac(test_env):
    db, client = test_env
    patil = db.query(models.Patient).filter_by(full_name="Mrs. Patil").first()

    # Clinic PIN
    assert client.post("/api/auth/verify-pin", json={"patient_id": patil.id, "pin": "9999"}).status_code == 403
    assert client.post("/api/auth/verify-pin", json={"patient_id": patil.id, "pin": "1234"}).status_code == 200

    # Staff RBAC: nurse cannot create approved instruction, supervisor can
    nurse_tok = client.post("/api/auth/login", json={"email": "nurse@carenav.demo", "password": "nurse123"}).json()["access_token"]
    sup_tok = client.post("/api/auth/login", json={"email": "supervisor@carenav.demo", "password": "super123"}).json()["access_token"]

    payload = {
        "topic": "radiology", "department": "Radiology", "service_name": "X-Ray OPD",
        "content_en": "Open 9am-4pm.", "content_hi": "Subah 9 se 4.", "source": "Policy v1", "review_date": "2026-12-30",
    }
    assert client.post("/api/services/instructions", json=payload).status_code == 401
    assert client.post("/api/services/instructions", json=payload, headers={"Authorization": f"Bearer {nurse_tok}"}).status_code == 403
    assert client.post("/api/services/instructions", json=payload, headers={"Authorization": f"Bearer {sup_tok}"}).status_code == 201

    # Opt-out blocks outbound calls immediately
    client.post("/api/auth/opt-out", json={"patient_id": patil.id, "opted_out": True})
    call_res = client.post("/api/calls/outbound", json={
        "patient_id": patil.id, "to_number": "+919876501001", "language": "Hindi", "consent_confirmed": True,
    })
    assert call_res.status_code == 403


# --- Step 5: Approved instructions table with source & review date ---
def test_step5_approved_instructions_and_service_finder(test_env):
    db, client = test_env
    res = client.get("/api/services/find", params={"query": "cardiology", "language": "English"}).json()
    assert res["found"] is True
    assert res["results"][0]["source"]
    assert res["results"][0]["review_date"]

    missing = client.get("/api/services/find", params={"query": "astrology_nonexistent"}).json()
    assert missing["found"] is False

    patil = db.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    start = start_central_agent(db, patil.id, language="English")
    pin_resp = run_central_agent(db, start.conversation_id, patil.id, "1234", language="English")
    assert pin_resp.intent == "pin_verified"
    resp = run_central_agent(db, start.conversation_id, patil.id, "Cardiology OPD info", language="English")
    assert resp.active_agent == "information"
    assert "Source:" in resp.reply and "Reviewed:" in resp.reply


# --- Step 6: Real deadlines & automatic supervisor escalation (never auto-close) ---
def test_step6_real_deadline_auto_escalates_never_closes(test_env):
    db, _ = test_env
    patil = db.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    past_deadline = datetime.now(timezone.utc) - timedelta(minutes=5)
    ticket, created = create_care_ticket_dedup(
        db, patil.id, "Human Escalation", "Overdue test ticket", priority="High", deadline_at=past_deadline
    )
    assert created is True
    count = escalate_overdue_tickets(db)
    assert count >= 1

    db.refresh(ticket)
    assert ticket.escalated_to_supervisor is True
    assert ticket.supervisor_escalated_at is not None
    assert ticket.status == "Open"  # NEVER auto-closed!


# --- Step 7: Cancelled-session rebooking awaits per-patient confirmation ---
def test_step7_cancelled_session_per_patient_confirmation(test_env):
    db, _ = test_env
    patil = db.query(models.Patient).filter_by(full_name="Mrs. Patil").first()
    appt = db.query(models.Appointment).filter_by(patient_id=patil.id).first()

    res = cancel_doctor_session(db, "Dr. Mehta", "Cardiology", "Monday", reason="Doctor leave")
    assert res["affected_appointments"] == 1
    db.refresh(appt)
    assert appt.rebooking_status == "awaiting_patient_confirmation"
    assert appt.proposed_slot_id is not None
    assert appt.appointment_date == "Monday"  # NOT moved without patient confirmation!

    updated, err = confirm_rebook_appointment(db, appt.id, confirmed=True)
    assert err is None
    assert updated.status == "Rescheduled"
    assert updated.rebooking_status == "confirmed"
    assert updated.appointment_date != "Monday"


# --- Step 9: Whisper honest status / fallback ---
def test_step9_whisper_honest_status(test_env):
    _, client = test_env
    st = client.get("/api/speech/status").json()
    assert st["fallback"] == "text_input"
    if not st["whisper_installed"]:
        res = client.post("/api/speech/transcribe", files={"file": ("test.webm", b"abc", "audio/webm")})
        assert res.status_code == 503


# --- Step 10: Plivo + Pipecat + Sarvam honest unconfigured status ---
def test_step10_plivo_pipecat_sarvam_module(test_env):
    from voice.plivo_pipecat_sarvam import get_plivo_pipecat_sarvam_status
    st = get_plivo_pipecat_sarvam_status()
    assert st["provider"] == "plivo_pipecat_sarvam"
    assert "opted_out" in st["consent_rule"]
