from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
import models
from services.audit_service import log_audit


def normalize_day(day_text: str) -> str:
    text = day_text.strip().lower()
    mapping = {
        "monday": "Monday",
        "mon": "Monday",
        "somwar": "Monday",
        "सोमवार": "Monday",
        "tuesday": "Tuesday",
        "tue": "Tuesday",
        "tues": "Tuesday",
        "mangalwar": "Tuesday",
        "मंगलवार": "Tuesday",
        "wednesday": "Wednesday",
        "wed": "Wednesday",
        "budhwar": "Wednesday",
        "बुधवार": "Wednesday",
        "thursday": "Thursday",
        "thu": "Thursday",
        "thur": "Thursday",
        "guruwar": "Thursday",
        "गुरुवार": "Thursday",
        "friday": "Friday",
        "fri": "Friday",
        "shukrawar": "Friday",
        "शुक्रवार": "Friday",
        "saturday": "Saturday",
        "sat": "Saturday",
        "shaniwar": "Saturday",
        "शनिवार": "Saturday",
    }
    return mapping.get(text, day_text.strip())


def _time_sort_key(time_str: str) -> tuple[int, int]:
    """Sort '11:00 AM' before '03:30 PM' chronologically."""
    parts = time_str.strip().upper().split()
    hm = parts[0].split(":") if parts else ["0", "0"]
    hour = int(hm[0]) if hm[0].isdigit() else 0
    minute = int(hm[1]) if len(hm) > 1 and hm[1].isdigit() else 0
    meridiem = parts[1] if len(parts) > 1 else "AM"
    if meridiem == "AM":
        hour24 = 0 if hour == 12 else hour
    else:
        hour24 = 12 if hour == 12 else hour + 12
    return (hour24, minute)


def get_available_slots(
    db: Session,
    department: Optional[str] = None,
    doctor_name: Optional[str] = None,
    date_filter: Optional[str] = None,
) -> List[models.AppointmentSlot]:
    query = db.query(models.AppointmentSlot).filter(models.AppointmentSlot.is_available.is_(True))
    if department:
        query = query.filter(models.AppointmentSlot.department.ilike(department))
    if doctor_name:
        query = query.filter(models.AppointmentSlot.doctor_name.ilike(doctor_name))
    if date_filter:
        norm = normalize_day(date_filter)
        query = query.filter(models.AppointmentSlot.appointment_date.ilike(norm))
    slots = query.all()
    day_order = {"Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3, "Friday": 4, "Saturday": 5, "Sunday": 6}
    return sorted(
        slots,
        key=lambda s: (day_order.get(s.appointment_date, 9), _time_sort_key(s.appointment_time)),
    )


def get_primary_upcoming_appointment(db: Session, patient_id: int) -> Optional[models.Appointment]:
    return (
        db.query(models.Appointment)
        .filter(
            models.Appointment.patient_id == patient_id,
            models.Appointment.status.notin_(["Cancelled", "Completed"]),
        )
        .order_by(models.Appointment.id.desc())
        .first()
    )


def check_duplicate_appointment(
    db: Session,
    patient_id: int,
    department: str,
    appointment_date: str,
    appointment_time: str,
    exclude_id: Optional[int] = None,
) -> Optional[models.Appointment]:
    query = db.query(models.Appointment).filter(
        models.Appointment.patient_id == patient_id,
        models.Appointment.department.ilike(department),
        models.Appointment.appointment_date.ilike(normalize_day(appointment_date)),
        models.Appointment.appointment_time.ilike(appointment_time.strip()),
        models.Appointment.status != "Cancelled",
    )
    if exclude_id is not None:
        query = query.filter(models.Appointment.id != exclude_id)
    return query.first()


def create_appointment(
    db: Session,
    patient_id: int,
    doctor_name: str,
    department: str,
    appointment_date: str,
    appointment_time: str,
    status: str = "Pending",
    notes: Optional[str] = None,
) -> Tuple[Optional[models.Appointment], Optional[str]]:
    norm_date = normalize_day(appointment_date)
    norm_time = appointment_time.strip()

    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        return None, "Patient not found."

    dup = check_duplicate_appointment(db, patient_id, department, norm_date, norm_time)
    if dup:
        return None, f"Duplicate prevented: {patient.full_name} already has a {department} appointment on {norm_date} at {norm_time}."

    slot = (
        db.query(models.AppointmentSlot)
        .filter(
            models.AppointmentSlot.department.ilike(department),
            models.AppointmentSlot.doctor_name.ilike(doctor_name),
            models.AppointmentSlot.appointment_date.ilike(norm_date),
            models.AppointmentSlot.appointment_time.ilike(norm_time),
        )
        .first()
    )
    if slot and not slot.is_available:
        return None, f"Slot unavailable: {doctor_name} ({department}) on {norm_date} at {norm_time} is already occupied."

    if not slot:
        slot = models.AppointmentSlot(
            doctor_name=doctor_name,
            department=department,
            appointment_date=norm_date,
            appointment_time=norm_time,
            is_available=False,
        )
        db.add(slot)
    else:
        slot.is_available = False

    appt = models.Appointment(
        patient_id=patient_id,
        doctor_name=doctor_name,
        department=department,
        appointment_date=norm_date,
        appointment_time=norm_time,
        status=status or "Pending",
        reminder_status="Not Sent",
        notes=notes,
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)

    log_audit(
        db,
        action="APPOINTMENT_CREATED",
        description=f"Created appointment #{appt.id} for {patient.full_name} ({department}, {doctor_name}) on {norm_date} at {norm_time}.",
        patient_id=patient_id,
    )
    return appt, None


def reschedule_appointment(
    db: Session,
    appointment_id: int,
    new_slot_id: Optional[int] = None,
    new_date: Optional[str] = None,
    new_time: Optional[str] = None,
    confirmed: bool = False,
    reason: Optional[str] = None,
) -> Tuple[Optional[models.Appointment], Optional[str]]:
    if not confirmed:
        return None, "Confirmation required before rescheduling an appointment."

    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        return None, "Appointment not found."

    if new_slot_id:
        new_slot = db.query(models.AppointmentSlot).filter(models.AppointmentSlot.id == new_slot_id).first()
    elif new_date and new_time:
        new_slot = (
            db.query(models.AppointmentSlot)
            .filter(
                models.AppointmentSlot.department.ilike(appt.department),
                models.AppointmentSlot.appointment_date.ilike(normalize_day(new_date)),
                models.AppointmentSlot.appointment_time.ilike(new_time.strip()),
            )
            .first()
        )
    else:
        return None, "A target slot or date/time must be specified."

    if not new_slot:
        return None, "Requested slot does not exist in the schedule."

    if not new_slot.is_available:
        # Check if it's literally the same appointment already moved there (idempotent duplicate protection)
        if (
            appt.appointment_date.lower() == new_slot.appointment_date.lower()
            and appt.appointment_time.lower() == new_slot.appointment_time.lower()
        ):
            return None, f"Duplicate prevented: appointment is already scheduled for {new_slot.appointment_date} at {new_slot.appointment_time}."
        return None, f"Selected slot ({new_slot.appointment_date} at {new_slot.appointment_time}) is no longer available."

    dup = check_duplicate_appointment(
        db,
        appt.patient_id,
        appt.department,
        new_slot.appointment_date,
        new_slot.appointment_time,
        exclude_id=appt.id,
    )
    if dup:
        return None, "Duplicate prevented: patient already has an appointment at that date and time."

    old_date = appt.appointment_date
    old_time = appt.appointment_time
    old_doctor = appt.doctor_name

    # Release old slot
    old_slot = (
        db.query(models.AppointmentSlot)
        .filter(
            models.AppointmentSlot.department.ilike(appt.department),
            models.AppointmentSlot.doctor_name.ilike(old_doctor),
            models.AppointmentSlot.appointment_date.ilike(old_date),
            models.AppointmentSlot.appointment_time.ilike(old_time),
        )
        .first()
    )
    if old_slot:
        old_slot.is_available = True

    # Reserve new slot and update appointment atomically
    new_slot.is_available = False
    appt.appointment_date = new_slot.appointment_date
    appt.appointment_time = new_slot.appointment_time
    appt.doctor_name = new_slot.doctor_name
    appt.status = "Rescheduled"
    appt.reminder_status = "Prepared"
    note_suffix = f"Rescheduled from {old_date} {old_time} to {new_slot.appointment_date} {new_slot.appointment_time}."
    if reason:
        note_suffix += f" Reason: {reason}"
    appt.notes = f"{appt.notes} | {note_suffix}".strip(" |") if appt.notes else note_suffix

    db.commit()

    # Verify DB update succeeded
    db.expire_all()
    verified = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    verified_slot = db.query(models.AppointmentSlot).filter(models.AppointmentSlot.id == new_slot.id).first()
    if (
        not verified
        or verified.appointment_date != new_slot.appointment_date
        or verified.appointment_time != new_slot.appointment_time
        or not verified_slot
        or verified_slot.is_available is not False
    ):
        return None, "Database verification failed after rescheduling."

    patient = db.query(models.Patient).filter(models.Patient.id == verified.patient_id).first()
    pname = patient.full_name if patient else f"Patient #{verified.patient_id}"
    log_audit(
        db,
        action="APPOINTMENT_RESCHEDULED",
        description=(
            f"Rescheduled appointment #{verified.id} for {pname} ({verified.department}) "
            f"from {old_date} {old_time} to {verified.appointment_date} {verified.appointment_time}. "
            f"Old slot released, new slot reserved, DB verified."
        ),
        patient_id=verified.patient_id,
    )
    return verified, None


def create_care_ticket_dedup(
    db: Session,
    patient_id: int,
    ticket_type: str,
    issue: str,
    assigned_staff: str = "Nurse Priya (Triage)",
    deadline: str = "Today, 5:00 PM",
    priority: str = "Medium",
    notes: Optional[str] = None,
    dedup_key: Optional[str] = None,
) -> Tuple[models.CareTicket, bool]:
    """Create a care ticket unless an open/in-progress duplicate exists. Returns (ticket, created)."""
    if dedup_key:
        existing = (
            db.query(models.CareTicket)
            .filter(
                models.CareTicket.patient_id == patient_id,
                models.CareTicket.dedup_key == dedup_key,
                models.CareTicket.status.in_(["Open", "In Progress"]),
            )
            .first()
        )
        if existing:
            return existing, False

    ticket = models.CareTicket(
        patient_id=patient_id,
        ticket_type=ticket_type,
        issue=issue,
        assigned_staff=assigned_staff,
        deadline=deadline,
        priority=priority,
        status="Open",
        notes=notes,
        dedup_key=dedup_key,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    log_audit(
        db,
        action="TICKET_CREATED",
        description=f"Created {ticket_type} ticket #{ticket.id} (Priority: {priority}, Assigned: {assigned_staff}): {issue}",
        patient_id=patient_id,
    )
    return ticket, True


def cancel_doctor_session(
    db: Session,
    doctor_name: str,
    department: str,
    appointment_date: str,
    reason: str = "Doctor session cancelled by hospital administration",
) -> dict:
    norm_date = normalize_day(appointment_date)
    affected_appts = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_name.ilike(doctor_name),
            models.Appointment.department.ilike(department),
            models.Appointment.appointment_date.ilike(norm_date),
            models.Appointment.status.notin_(["Cancelled", "Completed"]),
        )
        .all()
    )

    slots = (
        db.query(models.AppointmentSlot)
        .filter(
            models.AppointmentSlot.doctor_name.ilike(doctor_name),
            models.AppointmentSlot.department.ilike(department),
            models.AppointmentSlot.appointment_date.ilike(norm_date),
        )
        .all()
    )
    for slot in slots:
        slot.is_available = False

    created_tickets = 0
    for appt in affected_appts:
        appt.status = "Reschedule Requested"
        appt.notes = f"{appt.notes} | Session cancelled: {reason}".strip(" |") if appt.notes else f"Session cancelled: {reason}"
        dedup_key = f"cancelled-session-{appt.id}-{norm_date.lower()}"
        _, created = create_care_ticket_dedup(
            db,
            patient_id=appt.patient_id,
            ticket_type="Cancelled Session",
            issue=(
                f"Session cancelled for {doctor_name} ({department}) on {norm_date} at {appt.appointment_time}. "
                f"Reason: {reason}. Follow-up rescheduling required."
            ),
            assigned_staff="Nurse Anita (Scheduling)",
            deadline="Today, 4:00 PM",
            priority="High",
            dedup_key=dedup_key,
        )
        if created:
            created_tickets += 1

    db.commit()
    log_audit(
        db,
        action="SESSION_CANCELLED",
        description=(
            f"Cancelled session for {doctor_name} ({department}) on {norm_date}. "
            f"Affected appointments: {len(affected_appts)}, follow-up tickets created: {created_tickets}."
        ),
        patient_id=affected_appts[0].patient_id if affected_appts else None,
    )
    return {
        "doctor_name": doctor_name,
        "department": department,
        "appointment_date": norm_date,
        "affected_appointments": len(affected_appts),
        "tickets_created": created_tickets,
        "slots_blocked": len(slots),
    }

