import type {
  Appointment,
  AppointmentSlot,
  AppSettings,
  AssistantResponse,
  AuditLog,
  CallProviderStatus,
  CallRecord,
  CareTicket,
  Conversation,
  DashboardData,
  Patient,
  PatientDetail,
  ReminderRecord,
  SchedulerStatus,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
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
  cancelReminder: (id: number) =>
    request<{ id: number; status: string }>(`/reminders/${id}/cancel`, { method: 'POST' }),
};

