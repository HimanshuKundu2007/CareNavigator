from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter(prefix="/api/traces", tags=["Agent Traces"])


@router.get("")
def list_traces(
    session_id: Optional[int] = Query(default=None),
    patient_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(models.AgentTrace)
    if session_id is not None:
        q = q.filter(models.AgentTrace.session_id == session_id)
    if patient_id is not None:
        q = q.filter(models.AgentTrace.patient_id == patient_id)
    rows = q.order_by(models.AgentTrace.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "patient_id": r.patient_id,
            "node_name": r.node_name,
            "intent": r.intent,
            "input_summary": r.input_summary,
            "output_summary": r.output_summary,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
