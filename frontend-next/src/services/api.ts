import type {
  AgentTrace,
  Appointment,
  AppointmentSlot,
  ApprovedInstruction,
  AppSettings,
  AssistantResponse,
  AuditLog,
  AuthLoginResponse,
  CallProviderStatus,
  CallRecord,
  CareTicket,
  Conversation,
  DashboardData,
  Patient,
  PatientDetail,
  ReminderRecord,
  SchedulerStatus,
  StaffUser,
  WhisperStatus,
} from '../types';

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || '/api').replace(/\/$/, '');
const TOKEN_KEY = 'carenav_staff_token';

export function getAuthToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (typeof window === 'undefined') return;
  if (token) window.localStorage.setItem(TOKEN_KEY, token);
  else window.localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options?.headers as Record<string, string>) || {}),
  };
  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {
      // keep status message
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Dashboard
  getDashboard: () => request<DashboardData>('/dashboard'),

  // Patients
  getPatients: (search?: string) =>
    request<Patient[]>(`/patients${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getPatientDetail: (id: number) => request<PatientDetail>(`/patients/${id}`),
  createPatient: (payload: Partial<Patient>) =>
    request<Patient>('/patients', { method: 'POST', body: JSON.stringify(payload) }),
  updatePatient: (id: number, payload: Partial<Patient>) =>
    request<Patient>(`/patients/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deletePatient: (id: number) =>
    request<{ deleted: boolean }>(`/patients/${id}`, { method: 'DELETE' }),

  // Appointments
  getAppointments: (status?: string) =>
    request<Appointment[]>(`/appointments${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  getSlots: (params?: { department?: string; date?: string; available_only?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.department) q.set('department', params.department);
    if (params?.date) q.set('date', params.date);
    if (params?.available_only !== undefined) q.set('available_only', String(params.available_only));
    const qs = q.toString();
    return request<AppointmentSlot[]>(`/appointments/slots${qs ? `?${qs}` : ''}`);
  },
  createAppointment: (payload: {
    patient_id: number;
    doctor_name: string;
    department: string;
    appointment_date: string;
    appointment_time: string;
    notes?: string;
  }) => request<Appointment>('/appointments', { method: 'POST', body: JSON.stringify(payload) }),
  confirmAppointment: (id: number) =>
    request<Appointment>(`/appointments/${id}/confirm`, { method: 'POST' }),
  cancelAppointment: (id: number) =>
    request<Appointment>(`/appointments/${id}/cancel`, { method: 'POST' }),
  rescheduleAppointment: (
    id: number,
    payload: { new_slot_id: number; confirmed: boolean; reason?: string }
  ) =>
    request<Appointment>(`/appointments/${id}/reschedule`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  sendReminder: (id: number) =>
    request<{ id: number; reminder_status: string }>(`/appointments/${id}/reminder`, { method: 'POST' }),
  cancelDoctorSession: (payload: {
    doctor_name: string;
    department: string;
    appointment_date: string;
    reason?: string;
  }) =>
    request<{
      doctor_name: string;
      department: string;
      appointment_date: string;
      affected_appointments: number;
      tickets_created: number;
      slots_blocked: number;
    }>('/appointments/cancel-session', { method: 'POST', body: JSON.stringify(payload) }),

  // Assistant
  startAssistant: (patient_id: number, language: string) =>
    request<AssistantResponse>('/assistant/start', {
      method: 'POST',
      body: JSON.stringify({ patient_id, language }),
    }),
  sendAssistantMessage: (payload: {
    conversation_id: number;
    patient_id: number;
    message: string;
    language: string;
  }) =>
    request<AssistantResponse>('/assistant/message', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  endAssistant: (conversation_id: number) =>
    request<{ conversation_id: number; status: string }>(`/assistant/${conversation_id}/end`, {
      method: 'POST',
    }),

  // Tickets & Audit
  getTickets: (status?: string) =>
    request<CareTicket[]>(`/tickets${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  createTicket: (payload: {
    patient_id: number;
    ticket_type: string;
    issue: string;
    assigned_staff: string;
    deadline: string;
    priority: string;
    notes?: string;
  }) => request<CareTicket>('/tickets', { method: 'POST', body: JSON.stringify(payload) }),
  updateTicket: (id: number, payload: Partial<CareTicket>) =>
    request<CareTicket>(`/tickets/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  getAuditLogs: (limit = 50) => request<AuditLog[]>(`/tickets/audit-log?limit=${limit}`),

  // Conversations
  getConversations: () => request<Conversation[]>('/conversations'),
  deleteConversation: (id: number) =>
    request<{ deleted: boolean }>(`/conversations/${id}`, { method: 'DELETE' }),

  // Settings
  getSettings: () => request<AppSettings>('/settings'),
  resetDemo: () => request<{ reset: boolean; message: string }>('/settings/reset-demo', { method: 'POST' }),

  // Calls & Indian SIP
  getCallProviderStatus: () => request<CallProviderStatus>('/calls/provider-status'),
  getCalls: (direction?: string) =>
    request<CallRecord[]>(`/calls${direction ? `?direction=${encodeURIComponent(direction)}` : ''}`),
  initiateOutboundCall: (payload: {
    patient_id: number;
    to_number?: string;
    language: string;
    consent_confirmed: boolean;
  }) => request<CallRecord>('/calls/outbound', { method: 'POST', body: JSON.stringify(payload) }),

  // Reminders (APScheduler)
  getSchedulerStatus: () => request<SchedulerStatus>('/reminders/status'),
  getReminders: () => request<ReminderRecord[]>('/reminders'),
  createReminder: (payload: {
    patient_id: number;
    appointment_id?: number;
    channel: 'in_app' | 'voice_call' | 'sms';
    message: string;
    hours_from_now: number;
  }) => request<ReminderRecord>('/reminders', { method: 'POST', body: JSON.stringify(payload) }),
  runDueReminders: () => request<{ processed: number }>('/reminders/run-due', { method: 'POST' }),
  escalateOverdue: () => request<{ escalated: number }>('/reminders/escalate-overdue', { method: 'POST' }),
  cancelReminder: (id: number) =>
    request<{ id: number; status: string }>(`/reminders/${id}/cancel`, { method: 'POST' }),

  // Cancelled-session per-patient rebooking (Step 7)
  confirmRebook: (id: number, confirmed: boolean) =>
    request<Appointment>(`/appointments/${id}/confirm-rebook?confirmed=${confirmed}`, { method: 'POST' }),

  // Auth, Clinic PIN, Opt-Out (Step 4)
  loginStaff: (email: string, password: string) =>
    request<AuthLoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  getMe: () => request<StaffUser>('/auth/me'),
  verifyClinicPin: (patient_id: number, pin: string) =>
    request<{ verified: boolean; patient_id: number; full_name: string }>('/auth/verify-pin', {
      method: 'POST',
      body: JSON.stringify({ patient_id, pin }),
    }),
  setPatientOptOut: (patient_id: number, opted_out: boolean, reason?: string) =>
    request<{ patient_id: number; opted_out: boolean; consent_status: string }>('/auth/opt-out', {
      method: 'POST',
      body: JSON.stringify({ patient_id, opted_out, reason }),
    }),

  // Approved Services & Instructions (Step 5)
  getApprovedInstructions: () => request<ApprovedInstruction[]>('/services/instructions'),
  findService: (query: string, language = 'English') =>
    request<{ found: boolean; query: string; results: ApprovedInstruction[]; message?: string }>(
      `/services/find?query=${encodeURIComponent(query)}&language=${encodeURIComponent(language)}`
    ),
  createApprovedInstruction: (payload: Omit<ApprovedInstruction, 'id' | 'is_active' | 'content'>) =>
    request<ApprovedInstruction>('/services/instructions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Agent Traces (Step 3)
  getTraces: (limit = 100) => request<AgentTrace[]>(`/traces?limit=${limit}`),

  // Whisper STT (Step 9)
  getWhisperStatus: () => request<WhisperStatus>('/speech/status'),
};

