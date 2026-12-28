import React, { useEffect, useState } from 'react';
import { BellRing, Play, Plus, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { Patient, ReminderRecord, SchedulerStatus } from '../types';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';

interface RemindersProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const Reminders: React.FC<RemindersProps> = ({ onDataChanged, onNotify }) => {
  const [reminders, setReminders] = useState<ReminderRecord[]>([]);
  const [scheduler, setScheduler] = useState<SchedulerStatus | null>(null);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [createOpen, setCreateOpen] = useState(false);

  const [form, setForm] = useState({
    patient_id: 0,
    channel: 'in_app' as 'in_app' | 'voice_call' | 'sms',
    message: '',
    hours_from_now: 1,
  });

  const load = async () => {
    try {
      const [rRes, sRes, pRes] = await Promise.all([
        api.getReminders(),
        api.getSchedulerStatus(),
        api.getPatients(),
      ]);
      setReminders(rRes);
      setScheduler(sRes);
      setPatients(pRes);
      if (pRes.length > 0 && !form.patient_id) {
        setForm((f) => ({ ...f, patient_id: pRes[0].id }));
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load reminders', 'error');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createReminder(form);
      onNotify('Reminder scheduled.');
      setCreateOpen(false);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to schedule reminder', 'error');
    }
  };

  const handleRunDue = async () => {
    try {
      const res = await api.runDueReminders();
      onNotify(`Processed ${res.processed} due reminder(s).`);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to run due reminders', 'error');
    }
  };

  const handleCancel = async (id: number) => {
    try {
      await api.cancelReminder(id);
      onNotify(`Reminder #${id} cancelled.`);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to cancel reminder', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">Smart Reminders (APScheduler)</h2>
          <p className="text-sm text-slate-600">
            Schedule appointment follow-ups. SMS/phone channels require provider confirmation before marking sent.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleRunDue}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white border border-blue-200 text-sm font-medium text-[#1e3a5f] hover:bg-[#eef5ff]"
          >
            <Play className="w-4 h-4 text-blue-600" />
            Process Due Now
          </button>
          <button
            onClick={() => {
              setForm({ patient_id: patients[0]?.id || 0, channel: 'in_app', message: '', hours_from_now: 1 });
              setCreateOpen(true);
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Schedule Reminder
          </button>
        </div>
      </div>

      <div className="p-3.5 rounded-xl bg-[#eef5ff] border border-blue-100 text-xs text-[#1e3a5f] flex items-center gap-2">
        <BellRing className="w-4 h-4 text-blue-600" />
        <span>
          Scheduler mode: <strong>{scheduler?.mode || 'loading'}</strong>{' '}
          ({scheduler?.apscheduler_installed ? 'APScheduler active' : 'API trigger active — install apscheduler for 60s background ticks'})
        </span>
      </div>

      <div className="bg-white rounded-2xl border border-blue-100 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[#f5f9ff] border-b border-blue-100">
              <tr className="text-left text-xs font-semibold text-[#1e3a5f]">
                <th className="px-5 py-3.5">Patient</th>
                <th className="px-5 py-3.5">Channel</th>
                <th className="px-5 py-3.5">Message</th>
                <th className="px-5 py-3.5">Scheduled For</th>
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-blue-50">
              {reminders.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                    No reminders scheduled yet.
                  </td>
                </tr>
              ) : (
                reminders.map((r) => (
                  <tr key={r.id} className="hover:bg-[#f8fbff]">
                    <td className="px-5 py-3.5 font-medium text-[#0f2942]">{r.patient_name}</td>
                    <td className="px-5 py-3.5 uppercase text-xs font-semibold text-blue-700">{r.channel}</td>
                    <td className="px-5 py-3.5">
                      <div className="text-[#1e3a5f] text-xs">{r.message}</div>
                      {r.delivery_note && <div className="text-[11px] text-slate-400 mt-0.5">{r.delivery_note}</div>}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">
                      {new Date(r.scheduled_for).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={r.status === 'sent' ? 'Sent' : r.status === 'cancelled' ? 'Cancelled' : 'Pending'} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      {r.status === 'scheduled' || r.status === 'pending_provider' ? (
                        <button
                          onClick={() => handleCancel(r.id)}
                          className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50"
                          title="Cancel Reminder"
                        >
                          <XCircle className="w-4 h-4" />
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={createOpen} title="Schedule Smart Reminder" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Patient</label>
            <select
              value={form.patient_id}
              onChange={(e) => setForm({ ...form, patient_id: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              {patients.map((p) => (
                <option key={p.id} value={p.id}>{p.full_name}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Channel</label>
              <select
                value={form.channel}
                onChange={(e) => setForm({ ...form, channel: e.target.value as 'in_app' | 'voice_call' | 'sms' })}
                className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
              >
                <option value="in_app">In-App (Instant)</option>
                <option value="voice_call">Voice Call (Requires SIP)</option>
                <option value="sms">SMS (Requires Provider)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Hours From Now (0 = Due)</label>
              <input
                type="number"
                min={0}
                value={form.hours_from_now}
                onChange={(e) => setForm({ ...form, hours_from_now: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Message</label>
            <textarea
              required
              rows={3}
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              placeholder="Reminder: Your Cardiology appointment is tomorrow at 11:00 AM."
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700">
              Schedule
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

