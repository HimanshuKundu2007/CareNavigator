import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bell,
  CalendarPlus,
  Check,
  Download,
  RefreshCw,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import type { Appointment, AppointmentSlot, Patient } from '../types';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';

interface AppointmentsProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const Appointments: React.FC<AppointmentsProps> = ({ onDataChanged, onNotify }) => {
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [slots, setSlots] = useState<AppointmentSlot[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [dbLabel, setDbLabel] = useState<string>('the database');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const [createOpen, setCreateOpen] = useState(false);
  const [newAppt, setNewAppt] = useState({
    patient_id: 0,
    slot_id: 0,
    notes: '',
  });

  const [rescheduleTarget, setRescheduleTarget] = useState<Appointment | null>(null);
  const [availableForTarget, setAvailableForTarget] = useState<AppointmentSlot[]>([]);
  const [selectedSlotId, setSelectedSlotId] = useState<number>(0);
  const [confirmCheck, setConfirmCheck] = useState(false);

  const [cancelSessionOpen, setCancelSessionOpen] = useState(false);
  const [sessionForm, setSessionForm] = useState({
    doctor_name: 'Dr. Mehta',
    department: 'Cardiology',
    appointment_date: 'Monday',
    reason: 'Doctor unavailable — administrative cancellation',
  });

  const load = async (status = statusFilter) => {
    setLoading(true);
    try {
      const [apptsRes, slotsRes, ptsRes, settingsRes] = await Promise.all([
        api.getAppointments(status || undefined),
        api.getSlots({ available_only: true }),
        api.getPatients(),
        api.getSettings(),
      ]);
      setAppointments(apptsRes);
      setSlots(slotsRes);
      setPatients(ptsRes);
      setDbLabel(settingsRes.database);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load appointments', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load('');
  }, []);

  const handleConfirm = async (id: number) => {
    try {
      await api.confirmAppointment(id);
      onNotify(`Appointment #${id} confirmed`);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to confirm', 'error');
    }
  };

  const handleCancel = async (id: number) => {
    try {
      await api.cancelAppointment(id);
      onNotify(`Appointment #${id} cancelled & slot released`);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to cancel', 'error');
    }
  };

  const handleReminder = async (id: number) => {
    try {
      await api.sendReminder(id);
      onNotify(`Reminder sent for appointment #${id}`);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to send reminder', 'error');
    }
  };

  const openReschedule = async (appt: Appointment) => {
    setRescheduleTarget(appt);
    setConfirmCheck(false);
    try {
      const openSlots = await api.getSlots({ department: appt.department, available_only: true });
      setAvailableForTarget(openSlots);
      setSelectedSlotId(openSlots[0]?.id || 0);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to check slots', 'error');
    }
  };

  const submitReschedule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rescheduleTarget || !selectedSlotId) return;
    if (!confirmCheck) {
      onNotify('Please confirm before rescheduling the appointment.', 'error');
      return;
    }
    try {
      const updated = await api.rescheduleAppointment(rescheduleTarget.id, {
        new_slot_id: selectedSlotId,
        confirmed: true,
        reason: 'Staff-assisted rescheduling',
      });
      onNotify(`Rescheduled #${updated.id} to ${updated.appointment_date} at ${updated.appointment_time}`);
      setRescheduleTarget(null);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Reschedule failed', 'error');
    }
  };

  const submitCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const slot = slots.find((s) => s.id === newAppt.slot_id);
    if (!newAppt.patient_id || !slot) {
      onNotify('Select a patient and an available slot.', 'error');
      return;
    }
    try {
      await api.createAppointment({
        patient_id: newAppt.patient_id,
        doctor_name: slot.doctor_name,
        department: slot.department,
        appointment_date: slot.appointment_date,
        appointment_time: slot.appointment_time,
        notes: newAppt.notes,
      });
      onNotify('Appointment created and slot reserved.');
      setCreateOpen(false);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create appointment', 'error');
    }
  };

  const submitCancelSession = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.cancelDoctorSession(sessionForm);
      onNotify(
        `Session cancelled: ${res.affected_appointments} appointment(s) flagged, ${res.tickets_created} follow-up ticket(s) created.`
      );
      setCancelSessionOpen(false);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to cancel session', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">Appointments & Live Slots</h2>
          <p className="text-sm text-slate-600">
            Duplicate bookings prevented automatically. Rescheduling requires confirmation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => {
              const header = ['ID', 'Patient', 'Department', 'Doctor', 'Day', 'Time', 'Status', 'Reminder', 'Rebooking Status'];
              const rows = appointments.map((a) => [
                a.id, a.patient_name || '', a.department, a.doctor_name, a.appointment_date, a.appointment_time, a.status, a.reminder_status, a.rebooking_status || 'none',
              ]);
              const csv = [header, ...rows].map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
              const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
              const url = URL.createObjectURL(blob);
              const link = document.createElement('a');
              link.href = url;
              link.download = 'carenavigator-appointments.csv';
              link.click();
              URL.revokeObjectURL(url);
              onNotify('Exported appointments to CSV.');
            }}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white border border-blue-200 text-[#1e3a5f] text-sm font-medium hover:bg-[#eef5ff] transition"
          >
            <Download className="w-4 h-4 text-blue-600" />
            Export CSV
          </button>
          <button
            onClick={() => setCancelSessionOpen(true)}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm font-medium hover:bg-amber-100 transition"
          >
            <AlertTriangle className="w-4 h-4" />
            Simulate Cancelled Session
          </button>
          <button
            onClick={() => {
              setNewAppt({ patient_id: patients[0]?.id || 0, slot_id: slots[0]?.id || 0, notes: '' });
              setCreateOpen(true);
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 shadow-sm transition"
          >
            <CalendarPlus className="w-4 h-4" />
            New Appointment
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        {['', 'Pending', 'Confirmed', 'Rescheduled', 'Reschedule Requested', 'Verification Pending', 'Cancelled'].map(
          (st) => (
            <button
              key={st || 'All'}
              onClick={() => {
                setStatusFilter(st);
                load(st);
              }}
              className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${statusFilter === st
                  ? 'bg-[#2563eb] text-white border-[#2563eb]'
                  : 'bg-white text-[#1e3a5f] border-blue-100 hover:bg-[#eef5ff]'
                }`}
            >
              {st || 'All'}
            </button>
          )
        )}
      </div>

      {/* Appointments Table */}
      <div className="bg-white rounded-2xl border border-blue-100 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[#f5f9ff] border-b border-blue-100">
              <tr className="text-left text-xs font-semibold text-[#1e3a5f]">
                <th className="px-5 py-3.5">Patient</th>
                <th className="px-5 py-3.5">Department / Doctor</th>
                <th className="px-5 py-3.5">Date & Time</th>
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5">Reminder</th>
                <th className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-blue-50">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                    Loading appointments...
                  </td>
                </tr>
              ) : appointments.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                    No appointments match this filter.
                  </td>
                </tr>
              ) : (
                appointments.map((a) => (
                  <tr key={a.id} className="hover:bg-[#f8fbff]">
                    <td className="px-5 py-3.5">
                      <div className="font-medium text-[#0f2942]">{a.patient_name}</div>
                      <div className="text-xs text-slate-400">#{a.id} • {a.patient_language}</div>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="text-[#0f2942] font-medium">{a.department}</div>
                      <div className="text-xs text-slate-500">{a.doctor_name}</div>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-[#1e3a5f]">
                      {a.appointment_date}, {a.appointment_time}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={a.status} />
                      {a.rebooking_status === 'awaiting_patient_confirmation' && (
                        <div className="mt-1.5 flex flex-wrap items-center gap-1">
                          <span className="text-[10px] font-semibold text-indigo-700 bg-indigo-50 border border-indigo-200 px-1.5 py-0.5 rounded">
                            Awaiting patient confirmation
                          </span>
                          <button
                            onClick={async () => {
                              try {
                                const upd = await api.confirmRebook(a.id, true);
                                onNotify(`Confirmed rebooking for #${upd.id} -> ${upd.appointment_date} ${upd.appointment_time}`);
                                await load();
                                onDataChanged();
                              } catch (err) {
                                onNotify(err instanceof Error ? err.message : 'Confirm rebook failed', 'error');
                              }
                            }}
                            className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-600 text-white hover:bg-emerald-700"
                          >
                            Confirm Slot
                          </button>
                          <button
                            onClick={async () => {
                              try {
                                await api.confirmRebook(a.id, false);
                                onNotify(`Patient declined proposed slot for #${a.id}.`);
                                await load();
                                onDataChanged();
                              } catch (err) {
                                onNotify(err instanceof Error ? err.message : 'Decline failed', 'error');
                              }
                            }}
                            className="text-[10px] font-semibold px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
                          >
                            Decline
                          </button>
                        </div>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={a.reminder_status} />
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center justify-end gap-1">
                        {a.status !== 'Confirmed' && a.status !== 'Cancelled' && (
                          <button
                            onClick={() => handleConfirm(a.id)}
                            className="p-2 rounded-lg text-emerald-700 hover:bg-emerald-50"
                            title="Confirm Appointment"
                          >
                            <Check className="w-4 h-4" />
                          </button>
                        )}
                        {a.status !== 'Cancelled' && (
                          <button
                            onClick={() => openReschedule(a)}
                            className="p-2 rounded-lg text-blue-700 hover:bg-[#eef5ff]"
                            title="Reschedule Appointment"
                          >
                            <RefreshCw className="w-4 h-4" />
                          </button>
                        )}
                        {a.status !== 'Cancelled' && (
                          <button
                            onClick={() => handleReminder(a.id)}
                            className="p-2 rounded-lg text-indigo-700 hover:bg-indigo-50"
                            title="Send Reminder"
                          >
                            <Bell className="w-4 h-4" />
                          </button>
                        )}
                        {a.status !== 'Cancelled' && (
                          <button
                            onClick={() => handleCancel(a.id)}
                            className="p-2 rounded-lg text-rose-600 hover:bg-rose-50"
                            title="Cancel Appointment"
                          >
                            <XCircle className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Visual Weekly Slot Calendar Grid */}
      <div className="bg-white rounded-2xl border border-blue-100 p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h3 className="font-semibold text-[#0f2942]">
            Weekly Open Slot Calendar ({slots.length} available)
          </h3>
          <span className="text-[11px] font-medium text-blue-700 bg-[#eef5ff] border border-blue-100 px-2.5 py-0.5 rounded-full">
            Live availability from database
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
          {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'].map((day) => {
            const daySlots = slots.filter((s) => s.appointment_date.toLowerCase() === day.toLowerCase());
            return (
              <div key={day} className="rounded-xl border border-blue-100 bg-[#f8fbff] overflow-hidden flex flex-col">
                <div className="px-3 py-2 bg-[#eef5ff] border-b border-blue-100 flex items-center justify-between">
                  <span className="text-xs font-bold text-[#0f2942]">{day.slice(0, 3)}</span>
                  <span className="text-[10px] font-semibold text-blue-700">{daySlots.length} open</span>
                </div>
                <div className="p-2.5 space-y-2 flex-1">
                  {daySlots.length === 0 ? (
                    <p className="text-[11px] text-slate-400 text-center py-3">No open slots</p>
                  ) : (
                    daySlots.map((s) => (
                      <div key={s.id} className="p-2 rounded-lg bg-white border border-blue-100 shadow-2xs">
                        <p className="text-xs font-bold text-blue-700">{s.appointment_time}</p>
                        <p className="text-[11px] font-medium text-[#0f2942] truncate">{s.department}</p>
                        <p className="text-[10px] text-slate-500 truncate">{s.doctor_name}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Create Modal */}
      <Modal open={createOpen} title="Create Appointment (Available Slots Only)" onClose={() => setCreateOpen(false)}>
        <form onSubmit={submitCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Patient</label>
            <select
              value={newAppt.patient_id}
              onChange={(e) => setNewAppt({ ...newAppt, patient_id: Number(e.target.value) })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name} ({p.assigned_clinic})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Available Slot</label>
            <select
              value={newAppt.slot_id}
              onChange={(e) => setNewAppt({ ...newAppt, slot_id: Number(e.target.value) })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              {slots.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.department} — {s.doctor_name} | {s.appointment_date}, {s.appointment_time}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Notes (optional)</label>
            <input
              value={newAppt.notes}
              onChange={(e) => setNewAppt({ ...newAppt, notes: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm"
              placeholder="Follow-up notes"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700">
              Book Slot
            </button>
          </div>
        </form>
      </Modal>

      {/* Reschedule Modal */}
      <Modal
        open={Boolean(rescheduleTarget)}
        title={rescheduleTarget ? `Reschedule: ${rescheduleTarget.patient_name}` : ''}
        onClose={() => setRescheduleTarget(null)}
      >
        {rescheduleTarget && (
          <form onSubmit={submitReschedule} className="space-y-4">
            <div className="p-3 rounded-xl bg-[#f5f9ff] border border-blue-100 text-xs text-[#1e3a5f]">
              Current: <strong>{rescheduleTarget.department}</strong> with {rescheduleTarget.doctor_name} on{' '}
              <strong>{rescheduleTarget.appointment_date}, {rescheduleTarget.appointment_time}</strong>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">
                Select Available Replacement Slot
              </label>
              {availableForTarget.length === 0 ? (
                <p className="text-sm text-rose-600">No open slots currently available for {rescheduleTarget.department}.</p>
              ) : (
                <select
                  value={selectedSlotId}
                  onChange={(e) => setSelectedSlotId(Number(e.target.value))}
                  className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
                >
                  {availableForTarget.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.appointment_date}, {s.appointment_time} ({s.doctor_name})
                    </option>
                  ))}
                </select>
              )}
            </div>
            <label className="flex items-start gap-2.5 text-xs text-[#1e3a5f] cursor-pointer">
              <input
                type="checkbox"
                checked={confirmCheck}
                onChange={(e) => setConfirmCheck(e.target.checked)}
                className="mt-0.5 rounded border-blue-300"
              />
              I confirm that the patient has approved this reschedule. Release the old slot and reserve the new slot in {dbLabel}.
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setRescheduleTarget(null)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
                Cancel
              </button>
              <button
                type="submit"
                disabled={!selectedSlotId || !confirmCheck}
                className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
              >
                Confirm Reschedule
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Cancel Session Modal */}
      <Modal
        open={cancelSessionOpen}
        title="Simulate Cancelled Doctor Session"
        onClose={() => setCancelSessionOpen(false)}
      >
        <form onSubmit={submitCancelSession} className="space-y-4">
          <p className="text-xs text-[#1e3a5f] bg-amber-50 border border-amber-200 p-3 rounded-xl">
            This flags all affected appointments as <strong>Reschedule Requested</strong>, blocks the session slots,
            and automatically creates Nurse follow-up tickets (no duplicates).
          </p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Doctor</label>
              <input
                value={sessionForm.doctor_name}
                onChange={(e) => setSessionForm({ ...sessionForm, doctor_name: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Department</label>
              <input
                value={sessionForm.department}
                onChange={(e) => setSessionForm({ ...sessionForm, department: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Day</label>
            <select
              value={sessionForm.appointment_date}
              onChange={(e) => setSessionForm({ ...sessionForm, appointment_date: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              <option value="Monday">Monday</option>
              <option value="Tuesday">Tuesday</option>
              <option value="Wednesday">Wednesday</option>
              <option value="Thursday">Thursday</option>
              <option value="Friday">Friday</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Reason</label>
            <input
              value={sessionForm.reason}
              onChange={(e) => setSessionForm({ ...sessionForm, reason: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCancelSessionOpen(false)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-xl bg-amber-600 text-white text-sm font-medium hover:bg-amber-700">
              Cancel Session & Create Tasks
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

