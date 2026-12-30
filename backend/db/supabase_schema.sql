-- =====================================================================
-- CareNavigator — Supabase PostgreSQL Schema
-- Run this in Supabase SQL Editor (Project > SQL Editor > New Query)
-- All 11 required tables with relationships, constraints, and RLS.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. USERS (Patients, Nurses, Admins)
CREATE TABLE IF NOT EXISTS users (
    id              BIGSERIAL PRIMARY KEY,
    auth_uid        UUID UNIQUE, -- maps to Supabase auth.users(id)
    patient_code    VARCHAR(32) UNIQUE,
    full_name       VARCHAR(150) NOT NULL,
    email           VARCHAR(180) UNIQUE,
    phone           VARCHAR(32) NOT NULL,
    role            VARCHAR(24) NOT NULL DEFAULT 'patient' CHECK (role IN ('patient', 'nurse', 'admin')),
    preferred_language VARCHAR(20) NOT NULL DEFAULT 'Hindi',
    assigned_clinic VARCHAR(120) NOT NULL DEFAULT 'General Medicine',
    consent_status  VARCHAR(32) NOT NULL DEFAULT 'Granted' CHECK (consent_status IN ('Granted', 'Pending', 'Declined')),
    is_demo         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. DOCTORS
CREATE TABLE IF NOT EXISTS doctors (
    id              BIGSERIAL PRIMARY KEY,
    full_name       VARCHAR(150) NOT NULL,
    department      VARCHAR(120) NOT NULL,
    specialization  VARCHAR(150),
    languages       VARCHAR(120) DEFAULT 'Hindi, English',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. AVAILABLE SLOTS
CREATE TABLE IF NOT EXISTS available_slots (
    id               BIGSERIAL PRIMARY KEY,
    doctor_id        BIGINT REFERENCES doctors(id) ON DELETE SET NULL,
    doctor_name      VARCHAR(150) NOT NULL,
    department       VARCHAR(120) NOT NULL,
    appointment_date VARCHAR(32) NOT NULL,
    appointment_time VARCHAR(32) NOT NULL,
    is_available     BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (doctor_name, department, appointment_date, appointment_time)
);

-- 4. APPOINTMENTS
CREATE TABLE IF NOT EXISTS appointments (
    id               BIGSERIAL PRIMARY KEY,
    patient_id       BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    doctor_id        BIGINT REFERENCES doctors(id) ON DELETE SET NULL,
    doctor_name      VARCHAR(150) NOT NULL,
    department       VARCHAR(120) NOT NULL,
    appointment_date VARCHAR(32) NOT NULL,
    appointment_time VARCHAR(32) NOT NULL,
    status           VARCHAR(40) NOT NULL DEFAULT 'Pending',
    reminder_status  VARCHAR(40) NOT NULL DEFAULT 'Not Sent',
    notes            TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (patient_id, department, appointment_date, appointment_time)
);

-- 5. CONVERSATION SESSIONS
CREATE TABLE IF NOT EXISTS conversation_sessions (
    id                  BIGSERIAL PRIMARY KEY,
    patient_id          BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    channel             VARCHAR(24) NOT NULL DEFAULT 'browser_voice', -- browser_voice, chat, phone_inbound, phone_outbound
    language            VARCHAR(20) NOT NULL DEFAULT 'Hindi',
    status              VARCHAR(40) NOT NULL DEFAULT 'Active',
    active_tool         VARCHAR(80),
    transcript          TEXT NOT NULL DEFAULT '',
    messages_json       JSONB NOT NULL DEFAULT '[]'::jsonb,
    pending_action_json JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. CALLS (Inbound & Outbound Indian telephony calls)
CREATE TABLE IF NOT EXISTS calls (
    id                BIGSERIAL PRIMARY KEY,
    patient_id        BIGINT REFERENCES users(id) ON DELETE SET NULL,
    direction         VARCHAR(16) NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    provider          VARCHAR(32) NOT NULL DEFAULT 'none', -- plivo, exotel, browser
    provider_call_id  VARCHAR(128) UNIQUE,
    from_number       VARCHAR(32),
    to_number         VARCHAR(32) NOT NULL,
    language          VARCHAR(20) NOT NULL DEFAULT 'Hindi',
    status            VARCHAR(32) NOT NULL DEFAULT 'initiated', -- initiated, ringing, connected, completed, failed, unconfigured
    duration_seconds  INTEGER NOT NULL DEFAULT 0,
    consent_obtained  BOOLEAN NOT NULL DEFAULT FALSE,
    recording_url     TEXT,
    summary           TEXT,
    actions_performed JSONB NOT NULL DEFAULT '[]'::jsonb,
    error_message     TEXT,
    started_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at          TIMESTAMPTZ
);

-- 7. CALL TRANSCRIPTS
CREATE TABLE IF NOT EXISTS call_transcripts (
    id          BIGSERIAL PRIMARY KEY,
    call_id     BIGINT NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
    speaker     VARCHAR(24) NOT NULL CHECK (speaker IN ('patient', 'assistant', 'system')),
    text        TEXT NOT NULL,
    language    VARCHAR(20) DEFAULT 'Hindi',
    timestamp   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. REMINDERS (APScheduler jobs)
CREATE TABLE IF NOT EXISTS reminders (
    id              BIGSERIAL PRIMARY KEY,
    patient_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    appointment_id  BIGINT REFERENCES appointments(id) ON DELETE CASCADE,
    channel         VARCHAR(24) NOT NULL DEFAULT 'in_app', -- in_app, voice_call, sms, whatsapp
    message         TEXT NOT NULL,
    scheduled_for   TIMESTAMPTZ NOT NULL,
    status          VARCHAR(32) NOT NULL DEFAULT 'scheduled', -- scheduled, pending_provider, sent, failed, cancelled
    delivery_note   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sent_at         TIMESTAMPTZ
);

-- 9. ESCALATIONS (Nurse / Human Escalations)
CREATE TABLE IF NOT EXISTS escalations (
    id              BIGSERIAL PRIMARY KEY,
    patient_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ticket_type     VARCHAR(40) NOT NULL DEFAULT 'Human Escalation',
    issue           TEXT NOT NULL,
    summary         TEXT,
    assigned_staff  VARCHAR(120) NOT NULL DEFAULT 'Nurse Priya (Triage)',
    deadline        VARCHAR(40) NOT NULL DEFAULT 'Today, 5:00 PM',
    priority        VARCHAR(20) NOT NULL DEFAULT 'Medium',
    status          VARCHAR(32) NOT NULL DEFAULT 'Open',
    notes           TEXT,
    dedup_key       VARCHAR(180),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. USER CONSENTS (Recording, AI calling, reminders)
CREATE TABLE IF NOT EXISTS user_consents (
    id           BIGSERIAL PRIMARY KEY,
    patient_id   BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    consent_type VARCHAR(40) NOT NULL, -- ai_call, call_recording, reminder_sms, data_processing
    granted      BOOLEAN NOT NULL DEFAULT FALSE,
    channel      VARCHAR(32) DEFAULT 'app',
    recorded_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. AGENT ACTIONS (Audit trail for every LangGraph tool execution)
CREATE TABLE IF NOT EXISTS agent_actions (
    id           BIGSERIAL PRIMARY KEY,
    patient_id   BIGINT REFERENCES users(id) ON DELETE SET NULL,
    session_id   BIGINT REFERENCES conversation_sessions(id) ON DELETE SET NULL,
    action       VARCHAR(80) NOT NULL,
    tool_name    VARCHAR(80),
    description  TEXT NOT NULL,
    verified     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Helpful indexes
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_calls_patient ON calls(patient_id);
CREATE INDEX IF NOT EXISTS idx_reminders_status ON reminders(status, scheduled_for);
CREATE INDEX IF NOT EXISTS idx_escalations_status ON escalations(status);
CREATE INDEX IF NOT EXISTS idx_agent_actions_patient ON agent_actions(patient_id);

-- Row Level Security (enable in production Supabase; configure policies to match auth roles)
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE call_transcripts ENABLE ROW LEVEL SECURITY;
ALTER TABLE reminders ENABLE ROW LEVEL SECURITY;
ALTER TABLE escalations ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_consents ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_actions ENABLE ROW LEVEL SECURITY;


-- =====================================================================
-- v3.0 Safe Incremental Migration (Steps 2, 3, 4, 5, 6, 7)
-- =====================================================================
ALTER TABLE users ADD COLUMN IF NOT EXISTS opted_out BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS pin_hash VARCHAR(256);
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR(256);

ALTER TABLE appointments ADD COLUMN IF NOT EXISTS request_id VARCHAR(80) UNIQUE;
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS proposed_slot_id INTEGER;
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS rebooking_status VARCHAR(40) NOT NULL DEFAULT 'none';

ALTER TABLE escalations ADD COLUMN IF NOT EXISTS deadline_at TIMESTAMPTZ;
ALTER TABLE escalations ADD COLUMN IF NOT EXISTS escalated_to_supervisor BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE escalations ADD COLUMN IF NOT EXISTS supervisor_escalated_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS agent_traces (
    id             BIGSERIAL PRIMARY KEY,
    session_id     BIGINT REFERENCES conversation_sessions(id) ON DELETE SET NULL,
    patient_id     BIGINT REFERENCES users(id) ON DELETE SET NULL,
    node_name      VARCHAR(60) NOT NULL,
    intent         VARCHAR(60),
    input_summary  TEXT,
    output_summary TEXT,
    status         VARCHAR(32) NOT NULL DEFAULT 'ok',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS approved_instructions (
    id           BIGSERIAL PRIMARY KEY,
    topic        VARCHAR(120) UNIQUE NOT NULL,
    department   VARCHAR(120) NOT NULL,
    service_name VARCHAR(160) NOT NULL,
    content_en   TEXT NOT NULL,
    content_hi   TEXT NOT NULL,
    source       VARCHAR(200) NOT NULL,
    review_date  VARCHAR(32) NOT NULL,
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
