"""
Tests for the 3 security & correctness requirements:
  1. Staff accounts are hidden from GET /api/patients, GET /api/patients/{id},
     and dashboard.metrics.total_patients.
  2. Voice/chat flow requires server-side Clinic PIN verification before sharing
     or changing any patient information (emergencies still get 108/112 + ticket!).
  3. Staff login (nurse/supervisor/admin) is required on the server for patient
     list, view, create, edit, and delete (unauth -> 401, patient role -> 403).
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import config
from database import Base, get_db
from main import app
import models
from seed import seed_database
from services.auth_service import create_access_token


@pytest.fixture()
def sec_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_sec.db"
    url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("CARENAV_DISABLE_DOTENV", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("DATABASE_URL", url)

    test_engine = create_engine(url, connect_args={"check_same_thread": False})
    assert test_engine.url.get_backend_name() == "sqlite"
    Base.metadata.create_all(bind=test_engine)
    SessionTest = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    db = SessionTest()
    seed_database(db)
    db.close()

    def override_get_db():
        s = SessionTest()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    nurse_tok = client.post("/api/auth/login", json={"email": "nurse@carenav.demo", "password": "nurse123"}).json()["access_token"]
    nurse_headers = {"Authorization": f"Bearer {nurse_tok}"}
    try:
        yield client, nurse_headers, SessionTest
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def test_1_staff_hidden_from_patients_and_counts(sec_env):
    client, nurse_headers, SessionTest = sec_env

    # Ensure DB actually contains both 3 patients and 3 staff accounts
    db = SessionTest()
    total_users = db.query(models.Patient).count()
    staff_users = db.query(models.Patient).filter(models.Patient.role != "patient").all()
    assert total_users == 6
    assert len(staff_users) == 3
    staff_id = staff_users[0].id
    db.close()

    # GET /api/patients hides all staff accounts
    listed = client.get("/api/patients", headers=nurse_headers).json()
    assert len(listed) == 3
    assert all(p["role"] == "patient" for p in listed)
    assert all("carenav.demo" not in p["full_name"].lower() for p in listed)

    # Direct view / edit / delete of a staff user via /api/patients/{id} returns 404
    assert client.get(f"/api/patients/{staff_id}", headers=nurse_headers).status_code == 404
    assert client.put(f"/api/patients/{staff_id}", json={"full_name": "Hacked"}, headers=nurse_headers).status_code == 404
    assert client.delete(f"/api/patients/{staff_id}", headers=nurse_headers).status_code == 404

    # Dashboard total_patients counts ONLY real patients (3, NOT 6)
    dash = client.get("/api/dashboard").json()
    assert dash["metrics"]["total_patients"] == 3


def test_2_voice_chat_requires_server_side_clinic_pin(sec_env):
    client, nurse_headers, SessionTest = sec_env
    patil = next(p for p in client.get("/api/patients", headers=nurse_headers).json() if p["full_name"] == "Mrs. Patil")

    # Start session: greeting must NOT reveal patient name or appointment details
    start = client.post("/api/assistant/start", json={"patient_id": patil["id"], "language": "English"}).json()
    conv_id = start["conversation_id"]
    assert "Mrs. Patil" not in start["reply"]
    assert "Cardiology" not in start["reply"]
    assert start["pending_action"]["type"] == "pin_verification"

    # Trying to read/reschedule without PIN -> denied
    denied = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "Move my Cardiology appointment to Tuesday",
        "language": "English",
    }).json()
    assert denied["intent"] == "pin_verification"
    assert denied["appointment_updated"] is False
    assert "Tuesday" not in denied["reply"]
    assert "Cardiology" not in denied["reply"]
    assert denied["pending_action"]["type"] == "pin_verification"

    # Wrong PIN -> still denied
    wrong = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "9999",
        "language": "English",
    }).json()
    assert wrong["intent"] == "pin_verification"
    assert wrong["pending_action"]["type"] == "pin_verification"

    # Symptom emergency BEFORE PIN STILL gets fixed 108/112 + urgent ticket!
    emerg = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "I have chest pain",
        "language": "English",
    }).json()
    assert emerg["safety_alert"] is True
    assert emerg["ticket_created"] is True
    assert "108" in emerg["reply"] and "112" in emerg["reply"]

    # Valid PIN ("1234") unlocks session!
    ok_pin = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "1234",
        "language": "English",
    }).json()
    assert ok_pin["intent"] == "pin_verified"
    assert "Mrs. Patil" in ok_pin["reply"]
    assert ok_pin["pending_action"]["type"] == "identity_check"

    # Verify DB appointment was NEVER touched before PIN
    db = SessionTest()
    appt = db.query(models.Appointment).filter_by(patient_id=patil["id"]).first()
    assert appt.appointment_date == "Monday"
    db.close()


def test_3_patient_routes_require_staff_login(sec_env):
    client, nurse_headers, _ = sec_env
    patil = next(p for p in client.get("/api/patients", headers=nurse_headers).json() if p["full_name"] == "Mrs. Patil")

    # Unauthenticated -> 401 on list, view, create, edit, delete
    assert client.get("/api/patients").status_code == 401
    assert client.get(f"/api/patients/{patil['id']}").status_code == 401
    assert client.post("/api/patients", json={"full_name": "X", "phone": "+919999999999"}).status_code == 401
    assert client.put(f"/api/patients/{patil['id']}", json={"full_name": "Y"}).status_code == 401
    assert client.delete(f"/api/patients/{patil['id']}").status_code == 401

    # Patient-role JWT -> 403 Forbidden
    patient_tok = create_access_token(user_id=patil["id"], role="patient")
    patient_headers = {"Authorization": f"Bearer {patient_tok}"}
    assert client.get("/api/patients", headers=patient_headers).status_code == 403
    assert client.get(f"/api/patients/{patil['id']}", headers=patient_headers).status_code == 403
    assert client.post("/api/patients", json={"full_name": "X", "phone": "+919999999999"}, headers=patient_headers).status_code == 403
    assert client.put(f"/api/patients/{patil['id']}", json={"full_name": "Y"}, headers=patient_headers).status_code == 403
    assert client.delete(f"/api/patients/{patil['id']}", headers=patient_headers).status_code == 403

    # Staff-role JWT -> allowed (list, create, view, edit, delete)
    created = client.post("/api/patients", json={
        "full_name": "Temp Demo Patient", "phone": "+919888877777", "preferred_language": "Hindi", "assigned_clinic": "Cardiology", "consent_status": "Granted",
    }, headers=nurse_headers)
    assert created.status_code == 201
    cid = created.json()["id"]
    assert client.get(f"/api/patients/{cid}", headers=nurse_headers).status_code == 200
    assert client.put(f"/api/patients/{cid}", json={"assigned_clinic": "General Medicine"}, headers=nurse_headers).status_code == 200
    assert client.delete(f"/api/patients/{cid}", headers=nurse_headers).status_code == 200
