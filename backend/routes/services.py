"""
Service Finding & Approved Instructions routes (Step 5).
Every instruction is served directly from the `approved_instructions` DB table
with explicit `source` and `review_date` — never fabricated.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
import models
from services.auth_service import require_roles
from services.audit_service import log_audit

router = APIRouter(prefix="/api/services", tags=["Services & Approved Instructions"])


class InstructionCreate(BaseModel):
    topic: str
    department: str
    service_name: str
    content_en: str
    content_hi: str
    source: str
    review_date: str  # YYYY-MM-DD


def _serialize(r: models.ApprovedInstruction):
    return {
        "id": r.id,
        "topic": r.topic,
        "department": r.department,
        "service_name": r.service_name,
        "content_en": r.content_en,
        "content_hi": r.content_hi,
        "source": r.source,
        "review_date": r.review_date,
        "is_active": r.is_active,
    }


@router.get("/instructions")
def list_instructions(
    department: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(models.ApprovedInstruction).filter(models.ApprovedInstruction.is_active.is_(True))
    if department:
        q = q.filter(models.ApprovedInstruction.department.ilike(f"%{department.strip()}%"))
    return [_serialize(r) for r in q.order_by(models.ApprovedInstruction.id.asc()).all()]


@router.get("/find")
def find_service(
    query: str = Query(..., min_length=1),
    language: str = Query(default="English"),
    db: Session = Depends(get_db),
):
    needle = query.strip().lower()
    rows = db.query(models.ApprovedInstruction).filter(models.ApprovedInstruction.is_active.is_(True)).all()
    matches = [
        r for r in rows
        if needle in r.topic.lower()
        or needle in r.department.lower()
        or needle in r.service_name.lower()
        or needle in r.content_en.lower()
    ]
    if not matches:
        return {
            "found": False,
            "query": query,
            "results": [],
            "message": "No approved hospital instruction matched that query. Please contact nursing staff.",
        }
    return {
        "found": True,
        "query": query,
        "results": [
            {
                **_serialize(r),
                "content": r.content_hi if language.lower() == "hindi" else r.content_en,
            }
            for r in matches
        ],
    }


@router.post("/instructions", status_code=201)
def create_instruction(
    payload: InstructionCreate,
    db: Session = Depends(get_db),
    staff: models.Patient = Depends(require_roles(["admin", "supervisor"])),
):
    existing = db.query(models.ApprovedInstruction).filter_by(topic=payload.topic.strip().lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="An instruction with that topic already exists.")
    row = models.ApprovedInstruction(
        topic=payload.topic.strip().lower(),
        department=payload.department.strip(),
        service_name=payload.service_name.strip(),
        content_en=payload.content_en.strip(),
        content_hi=payload.content_hi.strip(),
        source=payload.source.strip(),
        review_date=payload.review_date.strip(),
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_audit(
        db,
        action="INSTRUCTION_APPROVED",
        description=f"Added approved instruction '{row.topic}' (source={row.source}, review={row.review_date}) by {staff.email}.",
        patient_id=staff.id,
    )
    return _serialize(row)
