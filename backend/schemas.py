from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PatientBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=150)
    phone: str = Field(..., min_length=3, max_length=32)
    preferred_language: str = Field(default="English")
    assigned_clinic: str = Field(default="General Medicine")
    consent_status: str = Field(default="Granted")


class PatientCreate(PatientBase):
    pass


class PatientUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    phone: Optional[str] = Field(default=None, min_length=3, max_length=32)
    preferred_language: Optional[str] = None
    assigned_clinic: Optional[str] = None
    consent_status: Optional[str] = None


class PatientOut(PatientBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_code: Optional[str] = None
    role: str = "patient"
    opted_out: bool = False
    is_demo: bool = True
    created_at: datetime


class AppointmentBase(BaseModel):
    patient_id: int
    doctor_name: str
    department: str
    appointment_date: str
    appointment_time: str
    status: Optional[str] = "Pending"
    notes: Optional[str] = None
    request_id: Optional[str] = None


class AppointmentCreate(AppointmentBase):
    pass


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    request_id: Optional[str] = None
    patient_id: int
    patient_name: Optional[str] = None
    patient_language: Optional[str] = None
    doctor_name: str
    department: str
    appointment_date: str
    appointment_time: str
    status: str
    reminder_status: str
    proposed_slot_id: Optional[int] = None
    rebooking_status: str = "none"
    notes: Optional[str] = None
    created_at: datetime


class RescheduleRequest(BaseModel):
    new_slot_id: Optional[int] = None
    new_date: Optional[str] = None
    new_time: Optional[str] = None
    confirmed: bool = False
    reason: Optional[str] = None


class CancelSessionRequest(BaseModel):
    doctor_name: str
    department: str
    appointment_date: str
    reason: Optional[str] = "Doctor session cancelled by hospital administration"


class SlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    doctor_name: str
    department: str
    appointment_date: str
    appointment_time: str
    is_available: bool


class CareTicketCreate(BaseModel):
    patient_id: int
    ticket_type: str = "Human Escalation"
    issue: str
    assigned_staff: str = "Nurse Priya (Triage)"
    deadline: str = "Today, 5:00 PM"
    priority: str = "Medium"
    notes: Optional[str] = None


class CareTicketUpdate(BaseModel):
    assigned_staff: Optional[str] = None
    deadline: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class CareTicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    patient_name: Optional[str] = None
    patient_phone: Optional[str] = None
    ticket_type: str
    issue: str
    assigned_staff: str
    deadline: str
    deadline_at: Optional[datetime] = None
    escalated_to_supervisor: bool = False
    supervisor_escalated_at: Optional[datetime] = None
    priority: str
    status: str
    notes: Optional[str] = None
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: Optional[int] = None
    patient_name: Optional[str] = None
    action: str
    description: str
    created_at: datetime


class ConversationMessage(BaseModel):
    role: str  # assistant / patient / system
    text: str
    agent: Optional[str] = None
    timestamp: str
    intent: Optional[str] = None
    action_taken: Optional[str] = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    patient_name: Optional[str] = None
    transcript: str
    messages: List[ConversationMessage] = []
    language: str
    status: str
    active_agent: Optional[str] = None
    pending_action: Optional[dict[str, Any]] = None
    created_at: datetime


class AssistantStartRequest(BaseModel):
    patient_id: int
    language: str = "Hindi"


class AssistantMessageRequest(BaseModel):
    conversation_id: int
    patient_id: int
    message: str
    language: str = "Hindi"


class AssistantResponse(BaseModel):
    conversation_id: int
    reply: str
    language: str
    active_agent: str
    intent: str
    engine: str  # "gemini" or "local_workflow"
    engine_notice: Optional[str] = None
    action_taken: Optional[str] = None
    appointment_updated: bool = False
    ticket_created: bool = False
    safety_alert: bool = False
    pending_action: Optional[dict[str, Any]] = None
    suggested_replies: List[str] = []
    messages: List[ConversationMessage] = []

