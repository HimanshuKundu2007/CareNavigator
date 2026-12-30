from typing import Optional
from sqlalchemy.orm import Session
import models


def record_trace(
    db: Session,
    node_name: str,
    patient_id: Optional[int] = None,
    session_id: Optional[int] = None,
    intent: Optional[str] = None,
    input_summary: Optional[str] = None,
    output_summary: Optional[str] = None,
    status: str = "ok",
) -> models.AgentTrace:
    trace = models.AgentTrace(
        session_id=session_id,
        patient_id=patient_id,
        node_name=node_name,
        intent=intent,
        input_summary=(input_summary or "")[:500],
        output_summary=(output_summary or "")[:500],
        status=status,
    )
    db.add(trace)
    db.commit()
    db.refresh(trace)
    return trace
