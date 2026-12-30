from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Patient(Base):
    """Represents a user/patient/staff record in the Supabase `users` table."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    patient_code = Column(String(32), unique=True, index=True, nullable=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(180), unique=True, nullable=True)
    phone = Column(String(32), nullable=False)
    role = Column(String(24), nullable=False, default="patient")  # patient / nurse / supervisor / admin
    preferred_language = Column(String(20), nullable=False, default="English")
    assigned_clinic = Column(String(120), nullable=False, default="General Medicine")
    consent_status = Column(String(32), nullable=False, default="Granted")  # Granted / Pending / Declined
    opted_out = Column(Boolean, nullable=False, default=False)
    pin_hash = Column(String(256), nullable=True)
    password_hash = Column(String(256), nullable=True)
    is_demo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    appointments = relationship("Appointment", back_populates="patient", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="patient", cascade="all, delete-orphan")
    care_tickets = relationship("CareTicket", back_populates="patient", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="patient", cascade="all, delete-orphan")
    calls = relationship("Call", back_populates="patient", cascade="all, delete-orphan")
    reminders = relationship("Reminder", back_populates="patient", cascade="all, delete-orphan")
    consents = relationship("UserConsent", back_populates="patient", cascade="all, delete-orphan")


class Doctor(Base):
    __tablename__ = "doctors"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False, unique=True)
    department = Column(String(120), nullable=False)
    specialization = Column(String(150), nullable=True)
    languages = Column(String(120), nullable=False, default="Hindi, English")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint(
            "patient_id",
            "department",
            "appointment_date",
            "appointment_time",
            name="uq_patient_dept_datetime",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(80), unique=True, index=True, nullable=True)  # Idempotency key
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    doctor_name = Column(String(150), nullable=False)
    department = Column(String(120), nullable=False)
    appointment_date = Column(String(32), nullable=False)
    appointment_time = Column(String(32), nullable=False)
    status = Column(String(40), nullable=False, default="Pending")
    reminder_status = Column(String(40), nullable=False, default="Not Sent")
    # Cancelled-session per-patient rebooking fields (Step 7)
    proposed_slot_id = Column(Integer, nullable=True)
    rebooking_status = Column(String(40), nullable=False, default="none")
    # none / awaiting_patient_confirmation / confirmed / declined
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="appointments")


class AppointmentSlot(Base):
    __tablename__ = "available_slots"
    __table_args__ = (
        UniqueConstraint(
            "doctor_name",
            "department",
            "appointment_date",
            "appointment_time",
            name="uq_slot_doctor_dept_datetime",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    doctor_name = Column(String(150), nullable=False)
    department = Column(String(120), nullable=False)
    appointment_date = Column(String(32), nullable=False)
    appointment_time = Column(String(32), nullable=False)
    is_available = Column(Boolean, nullable=False, default=True)


class Conversation(Base):
    __tablename__ = "conversation_sessions"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    transcript = Column(Text, nullable=False, default="")
    messages_json = Column(Text, nullable=False, default="[]")
    language = Column(String(20), nullable=False, default="Hindi")
    status = Column(String(40), nullable=False, default="Active")
    active_agent = Column("active_tool", String(80), nullable=True, default="CareNavigator Agent")
    pending_action_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="conversations")


class CareTicket(Base):
    """Nurse escalations & verification tasks in Supabase `escalations`."""
    __tablename__ = "escalations"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ticket_type = Column(String(40), nullable=False, default="Human Escalation")
    issue = Column(Text, nullable=False)
    assigned_staff = Column(String(120), nullable=False, default="Nurse Priya (Triage)")
    deadline = Column(String(40), nullable=False, default="Today, 5:00 PM")
    # Real deadline & automatic supervisor escalation (Step 6) — NEVER auto-close
    deadline_at = Column(DateTime(timezone=True), nullable=True)
    escalated_to_supervisor = Column(Boolean, nullable=False, default=False)
    supervisor_escalated_at = Column(DateTime(timezone=True), nullable=True)
    priority = Column(String(20), nullable=False, default="Medium")
    status = Column(String(32), nullable=False, default="Open")
    notes = Column(Text, nullable=True)
    dedup_key = Column(String(180), nullable=True, index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="care_tickets")


class Call(Base):
    """Inbound and outbound Indian telephony calls (Plivo + Pipecat + Sarvam)."""
    __tablename__ = "calls"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    direction = Column(String(16), nullable=False, default="outbound")
    provider = Column(String(32), nullable=False, default="none")
    provider_call_id = Column(String(128), unique=True, nullable=True)
    from_number = Column(String(32), nullable=True)
    to_number = Column(String(32), nullable=False)
    language = Column(String(20), nullable=False, default="Hindi")
    status = Column(String(32), nullable=False, default="initiated")
    duration_seconds = Column(Integer, nullable=False, default=0)
    consent_obtained = Column(Boolean, nullable=False, default=False)
    recording_url = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    actions_performed_json = Column("actions_performed", Text, nullable=False, default="[]")
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=utcnow, nullable=False)
    ended_at = Column(DateTime, nullable=True)

    patient = relationship("Patient", back_populates="calls")
    transcripts = relationship("CallTranscript", back_populates="call", cascade="all, delete-orphan")


class CallTranscript(Base):
    __tablename__ = "call_transcripts"

    id = Column(Integer, primary_key=True, index=True)
    call_id = Column(Integer, ForeignKey("calls.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker = Column(String(24), nullable=False)
    text = Column(Text, nullable=False)
    language = Column(String(20), nullable=False, default="Hindi")
    timestamp = Column(DateTime, default=utcnow, nullable=False)

    call = relationship("Call", back_populates="transcripts")


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id", ondelete="CASCADE"), nullable=True)
    channel = Column(String(24), nullable=False, default="in_app")
    message = Column(Text, nullable=False)
    scheduled_for = Column(DateTime, nullable=False)
    status = Column(String(32), nullable=False, default="scheduled")
    # scheduled / pending_provider / sent / skipped_opt_out / failed / cancelled
    delivery_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    sent_at = Column(DateTime, nullable=True)

    patient = relationship("Patient", back_populates="reminders")


class UserConsent(Base):
    __tablename__ = "user_consents"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_type = Column(String(40), nullable=False)
    granted = Column(Boolean, nullable=False, default=False)
    channel = Column(String(32), nullable=False, default="app")
    recorded_at = Column(DateTime, default=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="consents")


class AuditLog(Base):
    __tablename__ = "agent_actions"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="audit_logs")


class AgentTrace(Base):
    """Per-node execution trace for the real LangGraph workflow (Step 2 & 3)."""
    __tablename__ = "agent_traces"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("conversation_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    node_name = Column(String(60), nullable=False)
    intent = Column(String(60), nullable=True)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="ok")
    created_at = Column(DateTime, default=utcnow, nullable=False)


class ApprovedInstruction(Base):
    """Database-backed approved healthcare instructions with source & review date (Step 5)."""
    __tablename__ = "approved_instructions"

    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String(120), unique=True, nullable=False, index=True)
    department = Column(String(120), nullable=False)
    service_name = Column(String(160), nullable=False)
    content_en = Column(Text, nullable=False)
    content_hi = Column(Text, nullable=False)
    source = Column(String(200), nullable=False)
    review_date = Column(String(32), nullable=False)  # ISO date YYYY-MM-DD
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
