"""
End-to-end CareNavigator workflow tests (isolated temporary SQLite DB).
Safety guarantees:
  1. Creates its own temporary SQLite engine per fixture — NEVER touches global database.engine
     or live Supabase even when pytest collects other test files first.
  2. Sets CARENAV_DISABLE_DOTENV=1 via monkeypatch so backend/.env with override=True
     can NEVER replace the test database or re-enable live Gemini during tests.
  3. Proves the bound test engine is local SQLite (never Supabase/PostgreSQL)
     before ANY drop_all / reset is executed.
  4. Verifies reset-demo is admin-only (401/403) and refuses PostgreSQL unless
     ALLOW_POSTGRES_DEMO_RESET=true.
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
from seed import seed_database
from routes.settings import get_active_database_label


def _assert_not_supabase(target_engine) -> None:
    backend = target_engine.url.get_backend_name().lower()
    url_str = str(target_engine.url).lower()
    assert backend == "sqlite", f"Refusing test reset: expected sqlite, got {backend}"
    assert "supabase" not in url_str, f"Refusing test reset: URL points to Supabase: {url_str}"
    assert "postgres" not in url_str, f"Refusing test reset: URL points to PostgreSQL: {url_str}"
    assert config.is_postgres() is False, "config.is_postgres() must be False during test"
    # Confirm reload_env() cannot overwrite test env while CARENAV_DISABLE_DOTENV=1
    before_url = config.os.environ.get("DATABASE_URL")
    config.reload_env()
    assert config.os.environ.get("DATABASE_URL") == before_url, "reload_env() overwrote test DATABASE_URL!"


@pytest.fixture()
def client_and_admin(tmp_path, monkeypatch):
    tmp_db_path = tmp_path / "test_workflows.db"
    test_url = f"sqlite:///{tmp_db_path.as_posix()}"

    monkeypatch.setenv("CARENAV_DISABLE_DOTENV", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("DATABASE_URL", test_url)
    monkeypatch.setattr(config, "DATABASE_URL", test_url)
    monkeypatch.delenv("ALLOW_POSTGRES_DEMO_RESET", raising=False)

    test_engine = create_engine(test_url, connect_args={"check_same_thread": False})
    _assert_not_supabase(test_engine)

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    db = TestingSession()
    seed_database(db)
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    admin_login = client.post("/api/auth/login", json={"email": "admin@carenav.demo", "password": "admin123"})
    assert admin_login.status_code == 200, admin_login.text
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    try:
        yield client, admin_headers, test_engine
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def _get_patil(client: TestClient, headers: dict):
    patients = client.get("/api/patients", headers=headers).json()
    return next(p for p in patients if p["full_name"] == "Mrs. Patil")


def _start_and_unlock(client: TestClient, patient_id: int, language: str = "Hindi"):
    start = client.post("/api/assistant/start", json={"patient_id": patient_id, "language": language}).json()
    assert start["pending_action"]["type"] == "pin_verification"
    pin = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patient_id,
        "message": "1234",
        "language": language,
    }).json()
    assert pin["intent"] == "pin_verified"
    return pin


def test_reset_demo_security_and_postgres_refusal(client_and_admin, monkeypatch):
    client, admin_headers, test_engine = client_and_admin
    _assert_not_supabase(test_engine)

    # 1. Unauthenticated -> 401
    assert client.post("/api/settings/reset-demo").status_code == 401

    # 2. Nurse (non-admin) -> 403
    nurse_login = client.post("/api/auth/login", json={"email": "nurse@carenav.demo", "password": "nurse123"})
    nurse_headers = {"Authorization": f"Bearer {nurse_login.json()['access_token']}"}
    assert client.post("/api/settings/reset-demo", headers=nurse_headers).status_code == 403

    # 3. Admin on temporary SQLite -> 200 and reports SQLite
    ok_res = client.post("/api/settings/reset-demo", headers=admin_headers)
    assert ok_res.status_code == 200, ok_res.text
    assert ok_res.json()["database"] == "SQLite"

    # 4. Admin on a PostgreSQL bind without ALLOW_POSTGRES_DEMO_RESET -> 403 refused!
    from services.auth_service import get_current_staff
    import models
    monkeypatch.delenv("ALLOW_POSTGRES_DEMO_RESET", raising=False)
    pg_url = "postgresql+psycopg2://user:pass@localhost:5432/fake_pg_never_connected"
    pg_engine = create_engine(pg_url)
    PgSession = sessionmaker(bind=pg_engine)

    def override_pg_db():
        s = PgSession()
        try:
            yield s
        finally:
            s.close()

    def override_admin():
        return models.Patient(id=999, full_name="Test Admin", email="admin@carenav.demo", role="admin", phone="+910000000000")

    app.dependency_overrides[get_db] = override_pg_db
    app.dependency_overrides[get_current_staff] = override_admin
    try:
        refused = client.post("/api/settings/reset-demo", headers=admin_headers)
        assert refused.status_code == 403
        assert "ALLOW_POSTGRES_DEMO_RESET" in refused.json()["detail"]
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        assert get_active_database_label(pg_engine) == "PostgreSQL"
        monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
        monkeypatch.setenv("SUPABASE_ANON_KEY", "dummy")
        assert get_active_database_label(pg_engine) == "Supabase PostgreSQL"
    finally:
        app.dependency_overrides.pop(get_current_staff, None)
        pg_engine.dispose()


def test_1_ai_appointment_rescheduling_hindi(client_and_admin):
    client, admin_headers, _ = client_and_admin
    patil = _get_patil(client, admin_headers)
    start = _start_and_unlock(client, patil["id"], language="Hindi")
    conv_id = start["conversation_id"]
    assert "Mrs. Patil" in start["reply"]

    r1 = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "Haan",
        "language": "Hindi",
    }).json()
    assert "Cardiology" in r1["reply"]

    r2 = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "Monday ko nahi aa sakti. Tuesday ko kar do.",
        "language": "Hindi",
    }).json()
    assert "Tuesday" in r2["reply"]
    assert "11:00 AM" in r2["reply"]
    assert r2["pending_action"]["type"] == "reschedule"

    r3 = client.post("/api/assistant/message", json={
        "conversation_id": conv_id,
        "patient_id": patil["id"],
        "message": "Haan",
        "language": "Hindi",
    }).json()
    assert r3["appointment_updated"] is True
    assert "Tuesday" in r3["reply"] and "11:00 AM" in r3["reply"]

    appts = client.get("/api/appointments").json()
    patil_appt = next(a for a in appts if a["patient_id"] == patil["id"])
    assert patil_appt["appointment_date"] == "Tuesday"
    assert patil_appt["appointment_time"] == "11:00 AM"
    assert patil_appt["status"] == "Rescheduled"


def test_2_visit_verification_exact_node_name(client_and_admin):
    client, admin_headers, _ = client_and_admin
    patil = _get_patil(client, admin_headers)
    start = _start_and_unlock(client, patil["id"], language="English")
    r = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "I have already visited the doctor yesterday.",
        "language": "English",
    }).json()
    assert r["ticket_created"] is True
    # Strict equality against LangGraph node name (old line 76 expected pre-LangGraph "Verification Agent")
    assert r["active_agent"] == "verification"
    appts = client.get("/api/appointments").json()
    patil_appt = next(a for a in appts if a["patient_id"] == patil["id"])
    assert patil_appt["status"] == "Verification Pending"
    tickets = client.get("/api/tickets").json()
    verify_ticket = next(t for t in tickets if t["ticket_type"] == "Visit Verification")
    resolved = client.put(f"/api/tickets/{verify_ticket['id']}", json={"status": "Resolved", "notes": "Verified in EHR"}).json()
    assert resolved["status"] == "Resolved"


def test_3_human_escalation_exact_node_name(client_and_admin):
    client, admin_headers, _ = client_and_admin
    patil = _get_patil(client, admin_headers)
    start = _start_and_unlock(client, patil["id"], language="English")
    r = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "I want to talk to a human nurse please.",
        "language": "English",
    }).json()
    assert r["ticket_created"] is True
    # Strict equality against LangGraph node name (old line 98 expected pre-LangGraph "Human Escalation Agent")
    assert r["active_agent"] == "escalation"
    tickets = client.get("/api/tickets").json()
    assert any(t["ticket_type"] == "Human Escalation" and t["patient_id"] == patil["id"] for t in tickets)


def test_4_cancelled_doctor_session(client_and_admin):
    client, _, _ = client_and_admin
    cancel_res = client.post("/api/appointments/cancel-session", json={
        "doctor_name": "Dr. Mehta",
        "department": "Cardiology",
        "appointment_date": "Monday",
        "reason": "Conference travel",
    }).json()
    assert cancel_res["affected_appointments"] == 1
    assert cancel_res["tickets_created"] == 1
    tickets = client.get("/api/tickets").json()
    assert any(t["ticket_type"] == "Cancelled Session" for t in tickets)


def test_5_duplicate_prevention_and_safety_alert(client_and_admin):
    client, admin_headers, _ = client_and_admin
    patil = _get_patil(client, admin_headers)
    dup_appt = client.post("/api/appointments", json={
        "patient_id": patil["id"],
        "doctor_name": "Dr. Mehta",
        "department": "Cardiology",
        "appointment_date": "Monday",
        "appointment_time": "10:00 AM",
    })
    assert dup_appt.status_code == 400
    assert "duplicate" in dup_appt.json()["detail"].lower()

    start = _start_and_unlock(client, patil["id"], language="English")
    first = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "Please let me talk to a nurse.",
        "language": "English",
    }).json()
    second = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "Please let me talk to a nurse.",
        "language": "English",
    }).json()
    assert first["ticket_created"] is True
    assert second["ticket_created"] is False

    safety_r = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "I am having severe chest pain",
        "language": "English",
    }).json()
    assert safety_r["safety_alert"] is True
    assert "108" in safety_r["reply"] and "112" in safety_r["reply"]


def test_settings_reports_actual_sqlite_db(client_and_admin):
    client, _, _ = client_and_admin
    st = client.get("/api/settings").json()
    assert st["database"] == "SQLite"
