export type PageId =
  | 'overview'
  | 'patients'
  | 'appointments'
  | 'assistant'
  | 'calls'
  | 'reminders'
  | 'services'
  | 'nurse'
  | 'conversations'
  | 'settings';

export interface Patient {
  id: number;
  patient_code?: string;
  full_name: string;
  phone: string;
  role?: string;
  preferred_language: string;
  assigned_clinic: string;
  consent_status: string;
  opted_out?: boolean;
  is_demo: boolean;
  created_at: string;
}

export interface Appointment {
  id: number;
  request_id?: string | null;
  patient_id: number;
  patient_name?: string;
  patient_language?: string;
  doctor_name: string;
  department: string;
  appointment_date: string;
  appointment_time: string;
  status: string;
  reminder_status: string;
  proposed_slot_id?: number | null;
  rebooking_status?: string;
  notes?: string;
  created_at: string;
}

export interface AppointmentSlot {
  id: number;
  doctor_name: string;
  department: string;
  appointment_date: string;
  appointment_time: string;
  is_available: boolean;
}

export interface CareTicket {
  id: number;
  patient_id: number;
  patient_name?: string;
  patient_phone?: string;
  ticket_type: string;
  issue: string;
  assigned_staff: string;
  deadline: string;
  deadline_at?: string | null;
  escalated_to_supervisor?: boolean;
  supervisor_escalated_at?: string | null;
  priority: string;
  status: string;
  notes?: string;
  created_at: string;
}

export interface AuditLog {
  id: number;
  patient_id?: number;
  patient_name?: string;
  action: string;
  description: string;
  created_at: string;
}

export interface ConversationMessage {
  role: string;
  text: string;
  agent?: string;
  timestamp: string;
  intent?: string;
  action_taken?: string;
}

export interface Conversation {
  id: number;
  patient_id: number;
  patient_name?: string;
  transcript: string;
  messages: ConversationMessage[];
  language: string;
  status: string;
  active_agent?: string;
  pending_action?: Record<string, unknown> | null;
  created_at: string;
}

export interface AssistantResponse {
  conversation_id: number;
  reply: string;
  language: string;
  active_agent: string;
  intent: string;
  engine: 'gemini' | 'local_workflow';
  engine_notice?: string | null;
  action_taken?: string | null;
  appointment_updated: boolean;
  ticket_created: boolean;
  safety_alert: boolean;
  pending_action?: Record<string, unknown> | null;
  suggested_replies: string[];
  messages: ConversationMessage[];
}

export interface DashboardData {
  metrics: {
    total_patients: number;
    total_appointments: number;
    upcoming_appointments: number;
    completed_appointments: number;
    confirmed_appointments: number;
    pending_confirmations: number;
    rescheduling_requests: number;
    open_care_tickets: number;
    total_calls: number;
    incoming_calls: number;
    outgoing_calls: number;
    pending_reminders: number;
  };
  status_breakdown: { status: string; count: number }[];
  upcoming_appointments: {
    id: number;
    patient_id: number;
    patient_name: string;
    doctor_name: string;
    department: string;
    appointment_date: string;
    appointment_time: string;
    status: string;
    reminder_status: string;
  }[];
  pending_followups: {
    id: number;
    patient_id: number;
    patient_name: string;
    ticket_type: string;
    issue: string;
    assigned_staff: string;
    deadline: string;
    priority: string;
    status: string;
  }[];
  recent_activity: {
    id: number;
    patient_id?: number;
    patient_name?: string;
    action: string;
    description: string;
    created_at: string;
  }[];
}

export interface PatientDetail {
  patient: Patient;
  appointments: Appointment[];
  conversations: Conversation[];
  tickets: CareTicket[];
}

export interface AppSettings {
  gemini_configured: boolean;
  gemini_model: string;
  ai_engine: string;
  orchestrator?: {
    architecture: string;
    langgraph_installed: boolean;
    mode: string;
  };
  demo_mode: boolean;
  voice_stack: string;
  sip_provider?: string;
  telephony_configured?: boolean;
  caller_id?: string | null;
  supabase_configured?: boolean;
  database: string;
  scheduler?: {
    apscheduler_installed: boolean;
    running: boolean;
    mode: string;
  };
  safety_policy: string;
}

export interface CallRecord {
  id: number;
  patient_id?: number | null;
  patient_name: string;
  direction: 'inbound' | 'outbound';
  provider: string;
  provider_call_id?: string | null;
  from_number?: string | null;
  to_number: string;
  language: string;
  status: string;
  duration_seconds: number;
  consent_obtained: boolean;
  summary?: string | null;
  actions_performed: string[];
  error_message?: string | null;
  started_at: string;
  ended_at?: string | null;
  transcripts: {
    id: number;
    speaker: string;
    text: string;
    language: string;
    timestamp: string;
  }[];
}

export interface CallProviderStatus {
  sip_provider: string;
  configured: boolean;
  caller_id?: string | null;
  supported_providers: string[];
  note: string;
}

export interface ReminderRecord {
  id: number;
  patient_id: number;
  patient_name: string;
  appointment_id?: number | null;
  channel: 'in_app' | 'voice_call' | 'sms';
  message: string;
  scheduled_for: string;
  status: string;
  delivery_note?: string | null;
  created_at: string;
  sent_at?: string | null;
}

export interface SchedulerStatus {
  apscheduler_installed: boolean;
  running: boolean;
  mode: string;
}

export interface StaffUser {
  id: number;
  full_name: string;
  email: string;
  role: 'nurse' | 'supervisor' | 'admin';
}

export interface AuthLoginResponse {
  access_token: string;
  token_type: string;
  user: StaffUser;
}

export interface AgentTrace {
  id: number;
  session_id?: number | null;
  patient_id?: number | null;
  node_name: string;
  intent?: string | null;
  input_summary?: string | null;
  output_summary?: string | null;
  status: string;
  created_at: string;
}

export interface ApprovedInstruction {
  id: number;
  topic: string;
  department: string;
  service_name: string;
  content_en: string;
  content_hi: string;
  content?: string;
  source: string;
  review_date: string;
  is_active: boolean;
}

export interface WhisperStatus {
  whisper_installed: boolean;
  backend?: string | null;
  model: string;
  tts: string;
  fallback: string;
  note: string;
}

