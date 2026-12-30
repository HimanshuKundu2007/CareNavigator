import React, { useEffect, useState } from 'react';
import { Eye, KeyRound, Pencil, Plus, Search, ShieldOff, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import type { Patient, PatientDetail } from '../types';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';

interface PatientsProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

const EMPTY_FORM = {
  full_name: '',
  phone: '',
  preferred_language: 'Hindi',
  assigned_clinic: 'Cardiology',
  consent_status: 'Granted',
};

export const Patients: React.FC<PatientsProps> = ({ onDataChanged, onNotify }) => {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Patient | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);

  const [detail, setDetail] = useState<PatientDetail | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Patient | null>(null);
  const [pinTarget, setPinTarget] = useState<Patient | null>(null);
  const [pinValue, setPinValue] = useState('');

  const load = async (q = search) => {
    setLoading(true);
    try {
      const list = await api.getPatients(q);
      setPatients(list);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load patients', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load('');
  }, []);

  const openAdd = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormOpen(true);
  };

  const openEdit = (p: Patient) => {
    setEditing(p);
    setForm({
      full_name: p.full_name,
      phone: p.phone,
      preferred_language: p.preferred_language,
      assigned_clinic: p.assigned_clinic,
      consent_status: p.consent_status,
    });
    setFormOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.updatePatient(editing.id, form);
        onNotify(`Updated patient ${form.full_name}`);
      } else {
        await api.createPatient(form);
        onNotify(`Added demo patient ${form.full_name}`);
      }
      setFormOpen(false);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Save failed', 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deletePatient(deleteTarget.id);
      onNotify(`Deleted demo patient ${deleteTarget.full_name}`);
      setDeleteTarget(null);
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Delete failed', 'error');
    }
  };

  const openDetail = async (id: number) => {
    try {
      const res = await api.getPatientDetail(id);
      setDetail(res);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load details', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">Patients</h2>
          <p className="text-sm text-slate-600">Manage fictional demonstration patient records and history</p>
        </div>
        <button
          onClick={openAdd}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 shadow-sm transition"
        >
          <Plus className="w-4 h-4" />
          Add Patient
        </button>
      </div>

      {/* Search bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          load(search);
        }}
        className="flex gap-2 max-w-md"
      >
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              if (!e.target.value) load('');
            }}
            placeholder="Search by name, phone, clinic, ID..."
            className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-blue-100 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-[#eef5ff] border border-blue-200 text-sm font-medium text-[#1e3a5f] hover:bg-blue-100 transition"
        >
          Search
        </button>
      </form>

      {/* Table */}
      <div className="bg-white rounded-2xl border border-blue-100 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[#f5f9ff] border-b border-blue-100">
              <tr className="text-left text-xs font-semibold text-[#1e3a5f]">
                <th className="px-5 py-3.5">Patient ID</th>
                <th className="px-5 py-3.5">Full Name</th>
                <th className="px-5 py-3.5">Phone</th>
                <th className="px-5 py-3.5">Language</th>
                <th className="px-5 py-3.5">Assigned Clinic</th>
                <th className="px-5 py-3.5">Consent</th>
                <th className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-blue-50">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-slate-500">
                    Loading patients...
                  </td>
                </tr>
              ) : patients.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-slate-500">
                    No matching patients found.
                  </td>
                </tr>
              ) : (
                patients.map((p) => (
                  <tr key={p.id} className="hover:bg-[#f8fbff]">
                    <td className="px-5 py-3.5 font-mono text-xs text-blue-700 font-semibold">
                      {p.patient_code || `PT-${1000 + p.id}`}
                    </td>
                    <td className="px-5 py-3.5 font-medium text-[#0f2942]">
                      {p.full_name}
                      <span className="ml-2 text-[10px] uppercase px-1.5 py-0.5 rounded bg-blue-50 text-blue-600 font-semibold">
                        Demo
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-[#1e3a5f]">{p.phone}</td>
                    <td className="px-5 py-3.5">{p.preferred_language}</td>
                    <td className="px-5 py-3.5">{p.assigned_clinic}</td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={p.consent_status} />
                      {p.opted_out && (
                        <span className="ml-1.5 inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                          Opted Out
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => {
                            setPinTarget(p);
                            setPinValue('');
                          }}
                          className="p-2 rounded-lg text-indigo-700 hover:bg-indigo-50"
                          title="Verify Clinic PIN (demo: 1234)"
                        >
                          <KeyRound className="w-4 h-4" />
                        </button>
                        <button
                          onClick={async () => {
                            try {
                              await api.setPatientOptOut(p.id, !p.opted_out);
                              onNotify(`${p.full_name} is now ${!p.opted_out ? 'opted out' : 'opted in'}.`);
                              await load();
                              onDataChanged();
                            } catch (err) {
                              onNotify(err instanceof Error ? err.message : 'Opt-out update failed', 'error');
                            }
                          }}
                          className={`p-2 rounded-lg ${p.opted_out ? 'text-emerald-700 hover:bg-emerald-50' : 'text-amber-700 hover:bg-amber-50'}`}
                          title={p.opted_out ? 'Opt patient back in' : 'Opt patient out of automated calls/reminders'}
                        >
                          <ShieldOff className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => openDetail(p.id)}
                          className="p-2 rounded-lg text-blue-700 hover:bg-[#eef5ff]"
                          title="View Details"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => openEdit(p)}
                          className="p-2 rounded-lg text-slate-600 hover:bg-slate-100"
                          title="Edit Patient"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(p)}
                          className="p-2 rounded-lg text-rose-600 hover:bg-rose-50"
                          title="Delete Demo Patient"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Modal */}
      <Modal
        open={formOpen}
        title={editing ? `Edit Patient: ${editing.full_name}` : 'Add Demo Patient'}
        onClose={() => setFormOpen(false)}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Full Name</label>
            <input
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30"
              placeholder="e.g., Mr. Patel (Demo)"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Phone Number</label>
            <input
              required
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30"
              placeholder="+91-98765-00000"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Preferred Language</label>
              <select
                value={form.preferred_language}
                onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
              >
                <option value="Hindi">Hindi</option>
                <option value="English">English</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Consent Status</label>
              <select
                value={form.consent_status}
                onChange={(e) => setForm({ ...form, consent_status: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
              >
                <option value="Granted">Granted</option>
                <option value="Pending">Pending</option>
                <option value="Declined">Declined</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Assigned Clinic</label>
            <select
              value={form.assigned_clinic}
              onChange={(e) => setForm({ ...form, assigned_clinic: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              <option value="Cardiology">Cardiology</option>
              <option value="General Medicine">General Medicine</option>
              <option value="Diabetes Follow-up">Diabetes Follow-up</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="px-4 py-2 rounded-xl border border-blue-200 text-sm font-medium text-[#1e3a5f]"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700"
            >
              {editing ? 'Save Changes' : 'Create Patient'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        open={Boolean(detail)}
        title={detail ? `${detail.patient.full_name} — Patient History` : ''}
        onClose={() => setDetail(null)}
        maxWidth="max-w-2xl"
      >
        {detail && (
          <div className="space-y-5 text-sm">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-4 rounded-xl bg-[#eef5ff] border border-blue-100">
              <div>
                <p className="text-[11px] text-slate-500">Patient ID</p>
                <p className="font-semibold text-[#0f2942]">{detail.patient.patient_code}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-500">Phone</p>
                <p className="font-semibold text-[#0f2942]">{detail.patient.phone}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-500">Clinic</p>
                <p className="font-semibold text-[#0f2942]">{detail.patient.assigned_clinic}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-500">Language</p>
                <p className="font-semibold text-[#0f2942]">{detail.patient.preferred_language}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-500">Consent</p>
                <StatusBadge value={detail.patient.consent_status} />
              </div>
            </div>

            <div>
              <h4 className="font-semibold text-[#0f2942] mb-2">Appointment History ({detail.appointments.length})</h4>
              {detail.appointments.length === 0 ? (
                <p className="text-xs text-slate-500">No appointments yet.</p>
              ) : (
                <div className="space-y-2">
                  {detail.appointments.map((a) => (
                    <div key={a.id} className="p-3 rounded-xl border border-blue-100 flex items-center justify-between">
                      <div>
                        <p className="font-medium text-[#0f2942]">{a.department} — {a.doctor_name}</p>
                        <p className="text-xs text-slate-500">{a.appointment_date}, {a.appointment_time}</p>
                      </div>
                      <StatusBadge value={a.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <h4 className="font-semibold text-[#0f2942] mb-2">Conversation History ({detail.conversations.length})</h4>
              {detail.conversations.length === 0 ? (
                <p className="text-xs text-slate-500">No AI voice conversations yet.</p>
              ) : (
                <div className="space-y-2">
                  {detail.conversations.map((c) => (
                    <div key={c.id} className="p-3 rounded-xl bg-[#f8fbff] border border-blue-100">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xs font-semibold text-blue-700">Session #{c.id} ({c.language})</span>
                        <StatusBadge value={c.status} />
                      </div>
                      <pre className="text-xs text-[#1e3a5f] whitespace-pre-wrap font-sans max-h-32 overflow-y-auto">
                        {c.transcript}
                      </pre>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Verify Clinic PIN Modal */}
      <Modal
        open={Boolean(pinTarget)}
        title={pinTarget ? `Verify Clinic PIN — ${pinTarget.full_name}` : ''}
        onClose={() => setPinTarget(null)}
        maxWidth="max-w-sm"
      >
        {pinTarget && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await api.verifyClinicPin(pinTarget.id, pinValue);
                onNotify(`Clinic PIN verified for ${pinTarget.full_name}.`);
                setPinTarget(null);
              } catch (err) {
                onNotify(err instanceof Error ? err.message : 'Invalid Clinic PIN', 'error');
              }
            }}
            className="space-y-4"
          >
            <p className="text-xs text-slate-600">
              Demo fictional patients use Clinic PIN <strong className="font-mono">1234</strong>.
            </p>
            <input
              required
              type="password"
              value={pinValue}
              onChange={(e) => setPinValue(e.target.value)}
              placeholder="Enter 4-digit Clinic PIN"
              className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm font-mono tracking-widest"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setPinTarget(null)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700">
                Verify PIN
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        title="Confirm Delete Demo Patient"
        onClose={() => setDeleteTarget(null)}
        maxWidth="max-w-md"
      >
        {deleteTarget && (
          <div className="space-y-4">
            <p className="text-sm text-[#1e3a5f]">
              Are you sure you want to delete demo patient <strong>{deleteTarget.full_name}</strong>? Any active
              appointment slots they hold will be released.
            </p>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 rounded-xl border border-blue-200 text-sm font-medium text-[#1e3a5f]"
              >
                Cancel
              </button>
              <button
                onClick={handleDelete}
                className="px-4 py-2 rounded-xl bg-rose-600 text-white text-sm font-medium hover:bg-rose-700"
              >
                Delete Patient
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

