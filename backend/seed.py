from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
import models
from services.auth_service import hash_secret
from services.scheduler_service import compute_deadline_at


def seed_database(db: Session) -> None:
    """Seed fictional demonstration data idempotently."""
    # Seed doctors
    if db.query(models.Doctor).count() == 0:
        db.add_all([
            models.Doctor(full_name="Dr. Mehta", department="Cardiology", specialization="Interventional Cardiology", languages="Hindi, English"),
            models.Doctor(full_name="Dr. Rao", department="General Medicine", specialization="Internal Medicine", languages="English, Hindi"),
            models.Doctor(full_name="Dr. Kulkarni", department="Diabetes Follow-up", specialization="Endocrinology & Diabetes", languages="Hindi, Marathi, English"),
        ])
        db.commit()

    # Seed approved instructions table (Step 5)
    if db.query(models.ApprovedInstruction).count() == 0:
        db.add_all([
            models.ApprovedInstruction(
                topic="cardiology",
                department="Cardiology",
                service_name="Cardiology OPD & Follow-up",
                content_en="Cardiology OPD is open Mon-Sat, 9:00 AM to 5:00 PM. Please bring previous ECG reports and your current medication list. For chest pain or emergencies, call 108 or 112 immediately.",
                content_hi="Cardiology OPD Somwar se Shaniwar, subah 9 baje se shaam 5 baje tak khula hai. Kripya purani ECG report aur current dawai ki list saath laayein. Emergency mein turant 108 ya 112 par call karein.",
                source="CareNavigator Demo Hospital OPD Policy v2.1",
                review_date="2026-12-01",
                is_active=True,
            ),
            models.ApprovedInstruction(
                topic="general medicine",
                department="General Medicine",
                service_name="General Medicine OPD",
                content_en="General Medicine OPD operates Mon-Sat, 9:00 AM to 6:00 PM. Please arrive 15 minutes early for vitals registration and bring your patient ID.",
                content_hi="General Medicine OPD Somwar se Shaniwar, subah 9 baje se shaam 6 baje tak khula hai. Kripya vitals registration ke liye 15 minute pehle aayein.",
                source="CareNavigator Demo Hospital OPD Policy v2.1",
                review_date="2026-12-01",
                is_active=True,
            ),
            models.ApprovedInstruction(
                topic="diabetes follow-up",
                department="Diabetes Follow-up",
                service_name="Diabetes & Endocrinology Clinic",
                content_en="For Diabetes Follow-up visits, please bring your blood sugar log and latest HbA1c report if available. If advised fasting tests, fast 8-10 hours beforehand (plain water allowed).",
                content_hi="Diabetes Follow-up ke liye apni blood sugar log aur latest HbA1c report saath laayein. Agar fasting test bola gaya hai to 8-10 ghante pehle se fasting rakhein.",
                source="CareNavigator Demo Endocrinology Guidelines v1.4",
                review_date="2026-12-01",
                is_active=True,
            ),
            models.ApprovedInstruction(
                topic="emergency",
                department="Emergency",
                service_name="24x7 Emergency & Ambulance",
                content_en="In any medical emergency, call 108 (Ambulance) or 112 (National Emergency) immediately, or visit the nearest hospital emergency department.",
                content_hi="Kisi bhi medical emergency mein turant 108 (Ambulance) ya 112 (Emergency) par call karein ya nazdeeki hospital emergency jaayein.",
                source="National Emergency Services India (108/112)",
                review_date="2026-12-01",
                is_active=True,
            ),
        ])
        db.commit()

    # Seed fictional demo staff accounts (Step 4) if missing
    staff_defs = [
        ("ST-001", "Nurse Priya (Demo)", "nurse@carenav.demo", "+91-90000-00001", "nurse", "nurse123"),
        ("ST-002", "Dr. Nair Supervisor (Demo)", "supervisor@carenav.demo", "+91-90000-00002", "supervisor", "super123"),
        ("ST-003", "Admin CareNav (Demo)", "admin@carenav.demo", "+91-90000-00003", "admin", "admin123"),
    ]
    for code, name, email, phone, role, pwd in staff_defs:
        if not db.query(models.Patient).filter_by(email=email).first():
            db.add(models.Patient(
                patient_code=code,
                full_name=name,
                email=email,
                phone=phone,
                role=role,
                preferred_language="English",
                assigned_clinic="Administration",
                consent_status="Granted",
                password_hash=hash_secret(pwd),
                is_demo=True,
            ))
    db.commit()

    existing_patients = db.query(models.Patient).filter_by(role="patient").count()
    if existing_patients > 0:
        return

    demo_pin_hash = hash_secret("1234")  # Demo Clinic PIN for fictional patients: 1234

    patil = models.Patient(
        patient_code="PT-1001",
        full_name="Mrs. Patil",
        phone="+91-98765-01001",
        role="patient",
        preferred_language="Hindi",
        assigned_clinic="Cardiology",
        consent_status="Granted",
        opted_out=False,
        pin_hash=demo_pin_hash,
        is_demo=True,
    )
    sharma = models.Patient(
        patient_code="PT-1002",
        full_name="Mr. Sharma",
        phone="+91-98765-01002",
        role="patient",
        preferred_language="English",
        assigned_clinic="General Medicine",
        consent_status="Granted",
        opted_out=False,
        pin_hash=demo_pin_hash,
        is_demo=True,
    )
    verma = models.Patient(
        patient_code="PT-1003",
        full_name="Mrs. Verma",
        phone="+91-98765-01003",
        role="patient",
        preferred_language="Hindi",
        assigned_clinic="Diabetes Follow-up",
        consent_status="Granted",
        opted_out=False,
        pin_hash=demo_pin_hash,
        is_demo=True,
    )
    db.add_all([patil, sharma, verma])
    db.flush()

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

    appt_patil = models.Appointment(
        request_id="demo-seed-patil-001",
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
        request_id="demo-seed-sharma-001",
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
        request_id="demo-seed-verma-001",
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

    db.add(models.CareTicket(
        patient_id=verma.id,
        ticket_type="Rescheduling Request",
        issue="[DEMO] Follow-up reminder pending for Friday 09:00 AM Diabetes Follow-up.",
        assigned_staff="Nurse Priya (Triage)",
        deadline="24 hours",
        deadline_at=compute_deadline_at("Medium"),
        priority="Medium",
        status="Open",
        notes="Seeded demonstration task.",
        dedup_key="demo-seed-verma-reminder",
    ))

    db.add_all([
        models.UserConsent(patient_id=patil.id, consent_type="ai_call", granted=True, channel="demo_seed"),
        models.UserConsent(patient_id=patil.id, consent_type="call_recording", granted=True, channel="demo_seed"),
        models.UserConsent(patient_id=sharma.id, consent_type="ai_call", granted=True, channel="demo_seed"),
    ])

    db.add(models.Reminder(
        patient_id=patil.id,
        appointment_id=appt_patil.id,
        channel="in_app",
        message="[DEMO] Reminder: Cardiology follow-up with Dr. Mehta on Monday at 10:00 AM.",
        scheduled_for=datetime.now(timezone.utc) + timedelta(hours=12),
        status="scheduled",
        delivery_note="Queued for APScheduler in-app reminder.",
    ))

    db.add_all([
        models.AuditLog(patient_id=patil.id, action="DEMO_SEED", description="[DEMO] Seeded patient Mrs. Patil (PIN: 1234) with Cardiology appointment Monday 10:00 AM."),
        models.AuditLog(patient_id=sharma.id, action="DEMO_SEED", description="[DEMO] Seeded patient Mr. Sharma (PIN: 1234) with General Medicine appointment Wednesday 11:00 AM."),
        models.AuditLog(patient_id=verma.id, action="DEMO_SEED", description="[DEMO] Seeded patient Mrs. Verma (PIN: 1234) with Diabetes Follow-up appointment Friday 09:00 AM."),
    ])

    db.commit()
