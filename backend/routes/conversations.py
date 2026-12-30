import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
import models
from schemas import ConversationMessage, ConversationOut

router = APIRouter(prefix="/api/conversations", tags=["Conversation History"])


def _serialize_conv(c: models.Conversation, patient_map: dict[int, models.Patient]) -> ConversationOut:
    p = patient_map.get(c.patient_id)
    try:
        raw_msgs = c.messages_json
        if isinstance(raw_msgs, str):
            raw_msgs = json.loads(raw_msgs or "[]")
        if isinstance(raw_msgs, str):
            raw_msgs = json.loads(raw_msgs)
        messages = [ConversationMessage(**m) for m in (raw_msgs if isinstance(raw_msgs, list) else [])]
    except Exception:
        messages = []
    try:
        raw_pending = c.pending_action_json
        if isinstance(raw_pending, str):
            raw_pending = json.loads(raw_pending)
        if isinstance(raw_pending, str):
            raw_pending = json.loads(raw_pending)
        pending = raw_pending if isinstance(raw_pending, dict) else None
    except Exception:
        pending = None
    return ConversationOut(
        id=c.id,
        patient_id=c.patient_id,
        patient_name=p.full_name if p else f"Patient #{c.patient_id}",
        transcript=c.transcript,
        messages=messages,
        language=c.language,
        status=c.status,
        active_agent=c.active_agent,
        pending_action=pending,
        created_at=c.created_at,
    )


@router.get("", response_model=List[ConversationOut])
def list_conversations(
    patient_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(models.Conversation)
    if patient_id is not None:
        query = query.filter(models.Conversation.patient_id == patient_id)
    convs = query.order_by(models.Conversation.id.desc()).all()
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return [_serialize_conv(c, patient_map) for c in convs]


@router.get("/{conversation_id}", response_model=ConversationOut)
def get_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conv = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_conv(conv, patient_map)


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conv = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conv)
    db.commit()
    return {"deleted": True, "id": conversation_id}

