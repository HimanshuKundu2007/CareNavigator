import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from database import Base, SessionLocal, engine
import models
from seed import seed_database
from services.auth_service import hash_secret

STATEMENTS = [
    "ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check",
    "ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN ('patient', 'nurse', 'supervisor', 'admin'))",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS opted_out BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS pin_hash VARCHAR(256)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR(256)",
    "ALTER TABLE appointments ADD COLUMN IF NOT EXISTS request_id VARCHAR(80) UNIQUE",
    "ALTER TABLE appointments ADD COLUMN IF NOT EXISTS proposed_slot_id INTEGER",
    "ALTER TABLE appointments ADD COLUMN IF NOT EXISTS rebooking_status VARCHAR(40) NOT NULL DEFAULT 'none'",
    "ALTER TABLE escalations ADD COLUMN IF NOT EXISTS deadline_at TIMESTAMPTZ",
    "ALTER TABLE escalations ADD COLUMN IF NOT EXISTS escalated_to_supervisor BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE escalations ADD COLUMN IF NOT EXISTS supervisor_escalated_at TIMESTAMPTZ",
]


def run_migration() -> None:
    with engine.begin() as conn:
        for stmt in STATEMENTS:
            conn.execute(text(stmt))
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed_database(db)
        # Ensure existing demo patients have the demo Clinic PIN 1234 hashed
        for p in db.query(models.Patient).filter(models.Patient.role == "patient", models.Patient.pin_hash.is_(None)).all():
            p.pin_hash = hash_secret("1234")
        db.commit()
        print(
            "SUPABASE MIGRATED OK |",
            "users:", db.query(models.Patient).count(),
            "| staff:", db.query(models.Patient).filter(models.Patient.role != "patient").count(),
            "| approved_instructions:", db.query(models.ApprovedInstruction).count(),
            "| agent_traces:", db.query(models.AgentTrace).count(),
        )
    finally:
        db.close()


if __name__ == "__main__":
    run_migration()
