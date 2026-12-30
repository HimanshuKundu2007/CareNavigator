from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
import models
from schemas import AuditLogOut, CareTicketCreate, CareTicketOut, CareTicketUpdate
from services.appointment_service import create_care_ticket_dedup
from services.audit_service import log_audit

router = APIRouter(prefix="/api/tickets", tags=["Nurse Dashboard & Tickets"])


def _serialize_ticket(t: models.CareTicket, patient_map: dict[int, models.Patient]) -> CareTicketOut:
    p = patient_map.get(t.patient_id)
    return CareTicketOut(
        id=t.id,
        patient_id=t.patient_id,
        patient_name=p.full_name if p else f"Patient #{t.patient_id}",
        patient_phone=p.phone if p else None,
        ticket_type=t.ticket_type,
        issue=t.issue,
        assigned_staff=t.assigned_staff,
        deadline=t.deadline,
        deadline_at=t.deadline_at,
        escalated_to_supervisor=bool(t.escalated_to_supervisor),
        supervisor_escalated_at=t.supervisor_escalated_at,
        priority=t.priority,
        status=t.status,
        notes=t.notes,
        created_at=t.created_at,
    )


@router.get("", response_model=List[CareTicketOut])
def list_tickets(
    status: Optional[str] = Query(default=None),
    ticket_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(models.CareTicket)
    if status:
        query = query.filter(models.CareTicket.status == status)
    if ticket_type:
        query = query.filter(models.CareTicket.ticket_type == ticket_type)
    tickets = query.order_by(models.CareTicket.id.desc()).all()
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return [_serialize_ticket(t, patient_map) for t in tickets]


@router.post("", response_model=CareTicketOut, status_code=201)
def create_ticket(payload: CareTicketCreate, db: Session = Depends(get_db)):
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    ticket, _ = create_care_ticket_dedup(
        db,
        patient_id=payload.patient_id,
        ticket_type=payload.ticket_type,
        issue=payload.issue,
        assigned_staff=payload.assigned_staff,
        deadline=payload.deadline,
        priority=payload.priority,
        notes=payload.notes,
    )
    patient_map = {patient.id: patient}
    return _serialize_ticket(ticket, patient_map)


@router.put("/{ticket_id}", response_model=CareTicketOut)
def update_ticket(ticket_id: int, payload: CareTicketUpdate, db: Session = Depends(get_db)):
    ticket = db.query(models.CareTicket).filter(models.CareTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    old_status = ticket.status
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(ticket, k, v)
    db.commit()
    db.refresh(ticket)

    log_audit(
        db,
        action="TICKET_UPDATED",
        description=f"Updated ticket #{ticket.id} ({ticket.ticket_type}): status {old_status} -> {ticket.status}, assigned: {ticket.assigned_staff}.",
        patient_id=ticket.patient_id,
    )
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return _serialize_ticket(ticket, patient_map)


@router.get("/audit-log", response_model=List[AuditLogOut])
def get_audit_logs(limit: int = Query(default=50, le=200), db: Session = Depends(get_db)):
    logs = db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).limit(limit).all()
    patient_map = {p.id: p for p in db.query(models.Patient).all()}
    return [
        AuditLogOut(
            id=l.id,
            patient_id=l.patient_id,
            patient_name=patient_map[l.patient_id].full_name if l.patient_id in patient_map else None,
            action=l.action,
            description=l.description,
            created_at=l.created_at,
        )
        for l in logs
    ]

