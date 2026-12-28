from typing import Optional
from sqlalchemy.orm import Session
import models


def log_audit(
    db: Session,
    action: str,
    description: str,
    patient_id: Optional[int] = None,
) -> models.AuditLog:
    entry = models.AuditLog(
        patient_id=patient_id,
        action=action,
        description=description,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry

