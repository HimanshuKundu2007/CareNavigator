from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
import models


def seed_database(db: Session) -> None:
    """Seed fictional demonstration data if the database is empty. Safe to call on existing DBs."""
    # Seed doctors independently if empty
    if db.query(models.Doctor).count() == 0:
        db.add_all([
            models.Doctor(full_name="Dr. Mehta", department="Cardiology", specialization="Interventional Cardiology", languages="Hindi, English"),
            models.Doctor(full_name="Dr. Rao", department="General Medicine", specialization="Internal Medicine", languages="English, Hindi"),
            models.Doctor(full_name="Dr. Kulkarni", department="Diabetes Follow-up", specialization="Endocrinology & Diabetes", languages="Hindi, Marathi, English"),
        ])
        db.commit()

    existing = db.query(models.Patient).count()
    if existing > 0:
        return

    # Fictional demo patients
    patil = models.Patient(
        patient_code="PT-1001",
        full_name="Mrs. Patil",
        phone="+91-98765-01001",
        preferred_language="Hindi",
        assigned_clinic="Cardiology",
        consent_status="Granted",
        is_demo=True,
    )
    sharma = models.Patient(
        patient_code="PT-1002",
        full_name="Mr. Sharma",
        phone="+91-98765-01002",
        preferred_language="English",
        assigned_clinic="General Medicine",
        consent_status="Granted",
        is_demo=True,
    )
    verma = models.Patient(
        patient_code="PT-1003",
        full_name="Mrs. Verma",
        phone="+91-98765-01003",
        preferred_language="Hindi",
        assigned_clinic="Diabetes Follow-up",
        consent_status="Granted",
        is_demo=True,
    )
    db.add_all([patil, sharma, verma])
    db.flush()

    # Appointment slots
    slots = [
        models.AppointmentSlot(doctor_name="Dr. Mehta", department="Cardiology", appointment_date="Monday", appointment_time="10:00 AM", is_available=False),
        models.AppointmentSlot(doctor_name="Dr. Mehta", department="Cardiology", appointment_date="Monday", appointment_time="02:00 PM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Mehta", department="Cardiology", appointment_date="Tuesday", appointment_time="11:00 AM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Mehta", department="Cardiology", appointment_date="Tuesday", appointment_time="03:30 PM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Mehta", department="Cardiology", appointment_date="Thursday", appointment_time="10:30 AM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Rao", department="General Medicine", appointment_date="Wednesday", appointment_time="11:00 AM", is_available=False),
        models.AppointmentSlot(doctor_name="Dr. Rao", department="General Medicine", appointment_date="Thursday", appointment_time="10:00 AM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Rao", department="General Medicine", appointment_date="Friday", appointment_time="02:00 PM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Kulkarni", department="Diabetes Follow-up", appointment_date="Friday", appointment_time="09:00 AM", is_available=False),
        models.AppointmentSlot(doctor_name="Dr. Kulkarni", department="Diabetes Follow-up", appointment_date="Saturday", appointment_time="10:00 AM", is_available=True),
        models.AppointmentSlot(doctor_name="Dr. Kulkarni", department="Diabetes Follow-up", appointment_date="Tuesday", appointment_time="09:30 AM", is_available=True),
    ]
    db.add_all(slots)

    # Seeded appointments
    appt_patil = models.Appointment(
        patient_id=patil.id,
        doctor_name="Dr. Mehta",
        department="Cardiology",
        appointment_date="Monday",
        appointment_time="10:00 AM",
        status="Pending",
        reminder_status="Prepared",
        notes="[DEMO] Routine Cardiology follow-up. Alternative Tuesday 11:00 AM slot available.",
    )
    appt_sharma = models.Appointment(
        patient_id=sharma.id,
        doctor_name="Dr. Rao",
        department="General Medicine",
        appointment_date="Wednesday",
        appointment_time="11:00 AM",
        status="Confirmed",
        reminder_status="Sent",
        notes="[DEMO] General Medicine check-up confirmed.",
    )
    appt_verma = models.Appointment(
        patient_id=verma.id,
        doctor_name="Dr. Kulkarni",
        department="Diabetes Follow-up",
        appointment_date="Friday",
        appointment_time="09:00 AM",
        status="Pending",
        reminder_status="Not Sent",
        notes="[DEMO] Diabetes Follow-up appointment pending confirmation.",
    )
    db.add_all([appt_patil, appt_sharma, appt_verma])
    db.flush()

    # Seed one demo escalation ticket
    db.add(models.CareTicket(
        patient_id=verma.id,
        ticket_type="Rescheduling Request",
        issue="[DEMO] Follow-up reminder pending for Friday 09:00 AM Diabetes Follow-up.",
        assigned_staff="Nurse Priya (Triage)",
        deadline="Thursday, 4:00 PM",
        priority="Medium",
        status="Open",
        notes="Seeded demonstration task.",
        dedup_key="demo-seed-verma-reminder",
    ))

    # Seed demo consents
    db.add_all([
        models.UserConsent(patient_id=patil.id, consent_type="ai_call", granted=True, channel="demo_seed"),
        models.UserConsent(patient_id=patil.id, consent_type="call_recording", granted=True, channel="demo_seed"),
        models.UserConsent(patient_id=sharma.id, consent_type="ai_call", granted=True, channel="demo_seed"),
    ])

    # Seed one scheduled APScheduler reminder
    db.add(models.Reminder(
        patient_id=patil.id,
        appointment_id=appt_patil.id,
        channel="in_app",
        message="[DEMO] Reminder: Cardiology follow-up with Dr. Mehta on Monday at 10:00 AM.",
        scheduled_for=datetime.now(timezone.utc) + timedelta(hours=12),
        status="scheduled",
        delivery_note="Queued for APScheduler in-app reminder.",
    ))

    # Seed audit log
    db.add_all([
        models.AuditLog(
            patient_id=patil.id,
            action="DEMO_SEED",
            description="[DEMO] Seeded patient Mrs. Patil with Cardiology appointment on Monday at 10:00 AM.",
        ),
        models.AuditLog(
            patient_id=sharma.id,
            action="DEMO_SEED",
            description="[DEMO] Seeded patient Mr. Sharma with General Medicine appointment on Wednesday at 11:00 AM.",
        ),
        models.AuditLog(
            patient_id=verma.id,
            action="DEMO_SEED",
            description="[DEMO] Seeded patient Mrs. Verma with Diabetes Follow-up appointment on Friday at 09:00 AM.",
        ),
    ])

    db.commit()
