from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from config import (
    get_gemini_api_key,
    get_gemini_model,
    get_indian_caller_id,
    get_livekit_url,
    get_sip_provider,
    get_supabase_configured,
    is_livekit_configured,
    is_postgres,
    is_telephony_configured,
    reload_env,
)
from agents.central_agent import get_orchestrator_info
from database import Base, engine, get_db
from seed import seed_database
from services.audit_service import log_audit
from services.scheduler_service import get_scheduler_status

router = APIRouter(prefix="/api/settings", tags=["Settings"])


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
        "voice_stack": "LiveKit Agents (optional) + Browser Web Speech API fallback",
        "livekit_configured": is_livekit_configured(),
        "livekit_url": get_livekit_url() or None,
        "sip_provider": get_sip_provider(),
        "telephony_configured": is_telephony_configured(),
        "caller_id": get_indian_caller_id() or None,
        "supabase_configured": get_supabase_configured(),
        "database": "Supabase PostgreSQL" if is_postgres() else "SQLite (Local Dev — Supabase schema ready)",
        "scheduler": get_scheduler_status(),
        "safety_policy": "Administrative assistance only — no diagnosis, prescriptions, or treatment advice. For emergencies call 112 / 108.",
    }


@router.post("/reset-demo")
def reset_demo_data(db: Session = Depends(get_db)):
    """Reset the database back to clean fictional demonstration data."""
    db.close()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    from database import SessionLocal

    fresh_db = SessionLocal()
    try:
        seed_database(fresh_db)
        log_audit(
            fresh_db,
            action="DEMO_RESET",
            description="Reset database to fresh fictional CareNavigator demonstration data.",
        )
    finally:
        fresh_db.close()
    return {"reset": True, "message": "Demo data reset successfully."}
