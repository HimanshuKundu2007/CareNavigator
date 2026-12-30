import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, ClipboardEdit, Clock, Plus } from 'lucide-react';
import { api } from '../services/api';
import type { CareTicket, Patient } from '../types';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';

interface NurseDashboardProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
  refreshTick: number;
}

const STAFF_OPTIONS = [
  'Nurse Priya (Triage)',
  'Nurse Anita (Scheduling)',
  'Nurse Meera (Verification)',
  'Dr. Mehta (Escalation)',
];

export const NurseDashboard: React.FC<NurseDashboardProps> = ({
  onDataChanged,
  onNotify,
  refreshTick,
}) => {
  const [tickets, setTickets] = useState<CareTicket[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const [selected, setSelected] = useState<CareTicket | null>(null);
  const [editForm, setEditForm] = useState({
    assigned_staff: '',
    deadline: '',
    priority: 'Medium',
    status: 'Open',
    notes: '',
  });

  const [createOpen, setCreateOpen] = useState(false);
  const [newTicket, setNewTicket] = useState({
    patient_id: 0,
    ticket_type: 'Human Escalation',
    issue: '',
    assigned_staff: STAFF_OPTIONS[0],
    deadline: 'Today, 5:00 PM',
    priority: 'High',
  });

  const load = async (statusFilter = filter) => {
    setLoading(true);
    try {
      const [tRes, pRes] = await Promise.all([
        api.getTickets(statusFilter || undefined),
        api.getPatients(),
      ]);
      setTickets(tRes);
      setPatients(pRes);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load tickets', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [refreshTick]);

  const openTicket = (t: CareTicket) => {
    setSelected(t);
    setEditForm({
      assigned_staff: t.assigned_staff,
      deadline: t.deadline,
      priority: t.priority,
      status: t.status,
      notes: t.notes || '',
    });
  };

  const handleSaveTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.updateTicket(selected.id, editForm);
      onNotify(`Ticket #${selected.id} updated (${editForm.status})`);
      setSelected(null);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to update ticket', 'error');
    }
  };

  const quickResolve = async (t: CareTicket) => {
    try {
      await api.updateTicket(t.id, {
        status: 'Resolved',
        notes: (t.notes ? t.notes + ' | ' : '') + 'Manually verified and resolved by nurse.',
      });
      onNotify(`Ticket #${t.id} marked Resolved after manual verification.`);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to resolve ticket', 'error');
    }
  };

  const handleCreateTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createTicket(newTicket);
      onNotify('Care ticket created.');
      setCreateOpen(false);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to create ticket', 'error');
    }
  };

  const counts = {
    verification: tickets.filter((t) => t.ticket_type === 'Visit Verification' && t.status !== 'Resolved').length,
    escalation: tickets.filter((t) => (t.ticket_type === 'Human Escalation' || t.ticket_type === 'Safety Alert') && t.status !== 'Resolved').length,
    reschedule: tickets.filter((t) => (t.ticket_type === 'Rescheduling Request' || t.ticket_type === 'Cancelled Session') && t.status !== 'Resolved').length,
    open: tickets.filter((t) => t.status !== 'Resolved').length,
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">Nurse Dashboard</h2>
          <p className="text-sm text-slate-600">
            Review visit verifications, human escalations, safety alerts, and follow-up tickets.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={async () => {
              try {
                const res = await api.escalateOverdue();
                onNotify(`Checked overdue deadlines: ${res.escalated} ticket(s) escalated to supervisor.`);
                await load();
                onDataChanged();
              } catch (err) {
                onNotify(err instanceof Error ? err.message : 'Escalation check failed', 'error');
              }
            }}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm font-medium hover:bg-amber-100"
          >
            <AlertTriangle className="w-4 h-4" />
            Check Overdue Now
          </button>
          <button
            onClick={() => {
              setNewTicket({ ...newTicket, patient_id: patients[0]?.id || 0, issue: '' });
              setCreateOpen(true);
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            New Care Ticket
          </button>
        </div>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Pending Verification', value: counts.verification },
          { label: 'Human / Safety Escalations', value: counts.escalation },
          { label: 'Rescheduling / Cancelled', value: counts.reschedule },
          { label: 'Total Open Tickets', value: counts.open },
        ].map((c) => (
          <div key={c.label} className="p-4 rounded-2xl bg-[#eef5ff] border border-blue-100">
            <p className="text-2xl font-bold text-[#0f2942]">{c.value}</p>
            <p className="text-xs font-medium text-[#1e3a5f]/80 mt-0.5">{c.label}</p>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-2">
        {['', 'Open', 'In Progress', 'Resolved'].map((st) => (
          <button
            key={st || 'All'}
            onClick={() => {
              setFilter(st);
              load(st);
            }}
            className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${
              filter === st
                ? 'bg-[#2563eb] text-white border-[#2563eb]'
                : 'bg-white text-[#1e3a5f] border-blue-100 hover:bg-[#eef5ff]'
            }`}
          >
            {st || 'All'}
          </button>
        ))}
      </div>

      {/* Tickets Grid */}
      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading care tickets...</div>
      ) : tickets.length === 0 ? (
        <div className="p-10 rounded-2xl bg-white border border-blue-100 text-center text-sm text-slate-500">
          No care tickets found for this filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {tickets.map((t) => (
            <div
              key={t.id}
              className={`p-5 rounded-2xl bg-white border shadow-xs flex flex-col justify-between gap-4 ${
                t.priority === 'Urgent' ? 'border-rose-300 ring-1 ring-rose-100' : 'border-blue-100'
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-mono text-blue-700 font-semibold">Ticket #{t.id}</span>
                    <h3 className="text-base font-semibold text-[#0f2942]">
                      {t.patient_name}{' '}
                      <span className="text-xs font-normal text-slate-500">• {t.ticket_type}</span>
                    </h3>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge value={t.priority} />
                    <StatusBadge value={t.status} />
                  </div>
                </div>
                <p className="mt-2.5 text-sm text-[#1e3a5f] leading-relaxed">{t.issue}</p>
                {t.notes && (
                  <p className="mt-2 text-xs text-slate-600 bg-[#f5f9ff] p-2.5 rounded-lg border border-blue-50">
                    <strong>Notes:</strong> {t.notes}
                  </p>
                )}
              </div>

              <div className="pt-3 border-t border-blue-50 flex flex-wrap items-center justify-between gap-2">
                <div className="text-xs text-slate-500 space-y-0.5">
                  <div>Assigned: <span className="font-medium text-[#1e3a5f]">{t.assigned_staff}</span></div>
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <Clock className="w-3 h-3 text-slate-400" />
                    <span>
                      Due:{' '}
                      <span className="font-medium text-[#1e3a5f]">
                        {t.deadline_at ? new Date(t.deadline_at).toLocaleString() : t.deadline}
                      </span>
                    </span>
                    {t.escalated_to_supervisor && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-300">
                        Escalated to Supervisor
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => openTicket(t)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#eef5ff] text-blue-700 text-xs font-semibold hover:bg-blue-100"
                  >
                    <ClipboardEdit className="w-3.5 h-3.5" />
                    Manage
                  </button>
                  {t.status !== 'Resolved' && (
                    <button
                      onClick={() => quickResolve(t)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Mark Resolved
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Edit Ticket Modal */}
      <Modal
        open={Boolean(selected)}
        title={selected ? `Manage Ticket #${selected.id} — ${selected.patient_name}` : ''}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <form onSubmit={handleSaveTicket} className="space-y-4">
            <div className="p-3 rounded-xl bg-[#f5f9ff] border border-blue-100 text-xs text-[#1e3a5f]">
              <p><strong>Phone:</strong> {selected.patient_phone || 'N/A'}</p>
              <p className="mt-1"><strong>Issue:</strong> {selected.issue}</p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Assign Staff</label>
                <select
                  value={editForm.assigned_staff}
                  onChange={(e) => setEditForm({ ...editForm, assigned_staff: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
                >
                  {STAFF_OPTIONS.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Status</label>
                <select
                  value={editForm.status}
                  onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
                >
                  <option value="Open">Open</option>
                  <option value="In Progress">In Progress</option>
                  <option value="Resolved">Resolved</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Priority</label>
                <select
                  value={editForm.priority}
                  onChange={(e) => setEditForm({ ...editForm, priority: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
                >
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                  <option value="Urgent">Urgent</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Deadline</label>
                <input
                  value={editForm.deadline}
                  onChange={(e) => setEditForm({ ...editForm, deadline: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Nurse Notes</label>
              <textarea
                rows={3}
                value={editForm.notes}
                onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm"
                placeholder="Add manual verification or follow-up notes..."
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setSelected(null)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700">
                Save Ticket
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Create Ticket Modal */}
      <Modal open={createOpen} title="Create Care Ticket" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreateTicket} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Patient</label>
            <select
              value={newTicket.patient_id}
              onChange={(e) => setNewTicket({ ...newTicket, patient_id: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              {patients.map((p) => (
                <option key={p.id} value={p.id}>{p.full_name}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Type</label>
              <select
                value={newTicket.ticket_type}
                onChange={(e) => setNewTicket({ ...newTicket, ticket_type: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
              >
                <option value="Human Escalation">Human Escalation</option>
                <option value="Visit Verification">Visit Verification</option>
                <option value="Rescheduling Request">Rescheduling Request</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Priority</label>
              <select
                value={newTicket.priority}
                onChange={(e) => setNewTicket({ ...newTicket, priority: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
              >
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
                <option value="Urgent">Urgent</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Issue Description</label>
            <textarea
              required
              rows={3}
              value={newTicket.issue}
              onChange={(e) => setNewTicket({ ...newTicket, issue: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm"
              placeholder="Describe the follow-up task..."
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700">
              Create Ticket
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

