from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
import models
from schemas import AssistantMessageRequest, AssistantResponse, AssistantStartRequest
from agents.central_agent import get_orchestrator_info, run_central_agent, start_central_agent
from agents.tools import AVAILABLE_TOOLS
from services.audit_service import log_audit

router = APIRouter(prefix="/api/assistant", tags=["AI Voice Assistant"])


@router.get("/info")
def api_assistant_info():
    return {
        **get_orchestrator_info(),
        "tools": AVAILABLE_TOOLS,
    }


@router.post("/start", response_model=AssistantResponse)
def api_start_conversation(payload: AssistantStartRequest, db: Session = Depends(get_db)):
    try:
        return start_central_agent(db, patient_id=payload.patient_id, language=payload.language)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/message", response_model=AssistantResponse)
def api_send_message(payload: AssistantMessageRequest, db: Session = Depends(get_db)):
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    try:
        return run_central_agent(
            db,
            conversation_id=payload.conversation_id,
            patient_id=payload.patient_id,
            message=payload.message.strip(),
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/{conversation_id}/end")
def api_end_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conv = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.status == "Active":
        conv.status = "Completed"
    conv.pending_action_json = None
    db.commit()
    log_audit(
        db,
        action="CONVERSATION_ENDED",
        description=f"Ended conversation session #{conv.id} (Status: {conv.status}).",
        patient_id=conv.patient_id,
    )
    return {"conversation_id": conv.id, "status": conv.status}

