from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from config import (
    allow_postgres_demo_reset,
    get_gemini_api_key,
    get_gemini_model,
    get_indian_caller_id,
    get_sip_provider,
    get_supabase_configured,
    is_telephony_configured,
    reload_env,
)
from agents.central_agent import get_orchestrator_info
from database import Base, engine, get_db
import models
from seed import seed_database
from services.audit_service import log_audit
from services.auth_service import require_roles
from services.scheduler_service import get_scheduler_status

router = APIRouter(prefix="/api/settings", tags=["Settings"])


def get_active_database_label(target_engine=engine) -> str:
    """Report the database actually bound to the live SQLAlchemy engine."""
    backend = target_engine.url.get_backend_name().lower()
    if backend.startswith("postgres"):
        return "Supabase PostgreSQL" if get_supabase_configured() else "PostgreSQL"
    if backend == "sqlite":
        return "SQLite"
    return backend


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    reload_env()
    key = get_gemini_api_key()
    return {
        "gemini_configured": bool(key),
        "gemini_model": get_gemini_model(),
        "ai_engine": "gemini" if key else "local_workflow",
        "orchestrator": get_orchestrator_info(),
        "demo_mode": True,
        "voice_stack": "Whisper STT (Step 9) + Browser Web Speech API TTS",
        "sip_provider": get_sip_provider(),
        "telephony_configured": is_telephony_configured(),
        "caller_id": get_indian_caller_id() or None,
        "supabase_configured": get_supabase_configured(),
        "database": get_active_database_label(db.get_bind()),
        "scheduler": get_scheduler_status(),
        "safety_policy": "Administrative assistance only — no diagnosis, prescriptions, or treatment advice. For emergencies call 108 / 112.",
    }


@router.post("/reset-demo")
def reset_demo_data(
    db: Session = Depends(get_db),
    admin: models.Patient = Depends(require_roles(["admin"])),
):
    """Admin-only demo reset. Refuses to run on PostgreSQL unless ALLOW_POSTGRES_DEMO_RESET=true."""
    bind = db.get_bind()
    backend_name = bind.url.get_backend_name().lower()
    if backend_name.startswith("postgres") and not allow_postgres_demo_reset():
        raise HTTPException(
            status_code=403,
            detail="Refused: reset-demo is disabled on PostgreSQL. Set ALLOW_POSTGRES_DEMO_RESET=true explicitly to allow it.",
        )

    from sqlalchemy.orm import sessionmaker

    db.close()
    Base.metadata.drop_all(bind=bind)
    Base.metadata.create_all(bind=bind)
    FreshSession = sessionmaker(autocommit=False, autoflush=False, bind=bind, future=True)

    fresh_db = FreshSession()
    try:
        seed_database(fresh_db)
        log_audit(
            fresh_db,
            action="DEMO_RESET",
            description=f"Reset {get_active_database_label(bind)} database to fresh demo data by admin {admin.email}.",
            patient_id=admin.id,
        )
    finally:
        fresh_db.close()
    return {"reset": True, "database": get_active_database_label(bind), "message": "Demo data reset successfully."}
