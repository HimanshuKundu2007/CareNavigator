import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def reset_demo():
    res = client.post("/api/settings/reset-demo")
    assert res.status_code == 200, res.text


def get_patil():
    patients = client.get("/api/patients").json()
    return next(p for p in patients if p["full_name"] == "Mrs. Patil")


def run_all_tests():
    # TEST 1: Mrs. Patil Hindi AI appointment rescheduling
    reset_demo()
    patil = get_patil()
    start = client.post("/api/assistant/start", json={"patient_id": patil["id"], "language": "Hindi"}).json()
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

    # Verify DB state reflects Tuesday 11:00 AM
    appts = client.get("/api/appointments").json()
    patil_appt = next(a for a in appts if a["patient_id"] == patil["id"])
    assert patil_appt["appointment_date"] == "Tuesday"
    assert patil_appt["appointment_time"] == "11:00 AM"
    assert patil_appt["status"] == "Rescheduled"
    print("PASS: TEST 1 - AI Appointment Rescheduling (Mrs. Patil Hindi -> Tuesday 11:00 AM)")

    # TEST 2: Visit Verification (never auto-complete)
    reset_demo()
    patil = get_patil()
    start = client.post("/api/assistant/start", json={"patient_id": patil["id"], "language": "English"}).json()
    r = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "I have already visited the doctor yesterday.",
        "language": "English",
    }).json()
    assert r["ticket_created"] is True
    assert r["active_agent"] == "Verification Agent"
    appts = client.get("/api/appointments").json()
    patil_appt = next(a for a in appts if a["patient_id"] == patil["id"])
    assert patil_appt["status"] == "Verification Pending"
    tickets = client.get("/api/tickets").json()
    verify_ticket = next(t for t in tickets if t["ticket_type"] == "Visit Verification")
    # Nurse resolves manually
    resolved = client.put(f"/api/tickets/{verify_ticket['id']}", json={"status": "Resolved", "notes": "Verified in EHR"}).json()
    assert resolved["status"] == "Resolved"
    print("PASS: TEST 2 - Visit Verification (ticket created, nurse resolves manually)")

    # TEST 3: Human Escalation
    reset_demo()
    patil = get_patil()
    start = client.post("/api/assistant/start", json={"patient_id": patil["id"], "language": "English"}).json()
    r = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "I want to talk to a human nurse please.",
        "language": "English",
    }).json()
    assert r["ticket_created"] is True
    assert r["active_agent"] == "Human Escalation Agent"
    tickets = client.get("/api/tickets").json()
    assert any(t["ticket_type"] == "Human Escalation" and t["patient_id"] == patil["id"] for t in tickets)
    print("PASS: TEST 3 - Human Escalation (care ticket visible on nurse dashboard)")

    # TEST 4: Cancelled Doctor Session
    reset_demo()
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
    print("PASS: TEST 4 - Cancelled Doctor Session (affected appointment & ticket created)")

    # TEST 5: Duplicate Prevention
    reset_demo()
    patil = get_patil()
    dup_appt = client.post("/api/appointments", json={
        "patient_id": patil["id"],
        "doctor_name": "Dr. Mehta",
        "department": "Cardiology",
        "appointment_date": "Monday",
        "appointment_time": "10:00 AM",
    })
    assert dup_appt.status_code == 400
    assert "duplicate" in dup_appt.json()["detail"].lower()

    # Submit same escalation twice
    start = client.post("/api/assistant/start", json={"patient_id": patil["id"], "language": "English"}).json()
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
    print("PASS: TEST 5 - Duplicate Prevention (booking & ticket deduplication verified)")

    # Safety Alert Test
    safety_r = client.post("/api/assistant/message", json={
        "conversation_id": start["conversation_id"],
        "patient_id": patil["id"],
        "message": "I am having severe chest pain",
        "language": "English",
    }).json()
    assert safety_r["safety_alert"] is True
    assert "administrative" in safety_r["reply"].lower()
    print("PASS: SAFETY TEST - Emergency keyword triggers approved message and alert")

    # Reset back to clean demo state for user
    reset_demo()
    print("\nALL WORKFLOW TESTS PASSED!")


if __name__ == "__main__":
    run_all_tests()

