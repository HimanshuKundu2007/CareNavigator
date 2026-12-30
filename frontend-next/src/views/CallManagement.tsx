import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  PhoneCall,
  PhoneIncoming,
  PhoneOutgoing,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';
import type { CallProviderStatus, CallRecord, Patient } from '../types';
import { StatusBadge } from '../components/StatusBadge';

interface CallManagementProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const CallManagement: React.FC<CallManagementProps> = ({ onDataChanged, onNotify }) => {
  const [status, setStatus] = useState<CallProviderStatus | null>(null);
  const [calls, setCalls] = useState<CallRecord[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [dirFilter, setDirFilter] = useState<'all' | 'inbound' | 'outbound'>('all');

  const [patientId, setPatientId] = useState<number>(0);
  const [toNumber, setToNumber] = useState<string>('');
  const [language, setLanguage] = useState<'Hindi' | 'English'>('Hindi');
  const [consent, setConsent] = useState(false);
  const [calling, setCalling] = useState(false);

  const load = async () => {
    try {
      const [sRes, cRes, pRes] = await Promise.all([
        api.getCallProviderStatus(),
        api.getCalls(dirFilter === 'all' ? undefined : dirFilter),
        api.getPatients(),
      ]);
      const realPatients = pRes.filter((p) => !p.role || p.role === 'patient');
      setStatus(sRes);
      setCalls(cRes);
      setPatients(realPatients);
      if (realPatients.length > 0 && !patientId) {
        setPatientId(realPatients[0].id);
        setToNumber(realPatients[0].phone.replace(/-/g, ''));
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load calls', 'error');
    }
  };

  useEffect(() => {
    load();
  }, [dirFilter]);

  const handleOutbound = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!patientId) return;
    setCalling(true);
    try {
      const res = await api.initiateOutboundCall({
        patient_id: patientId,
        to_number: toNumber,
        language,
        consent_confirmed: consent,
      });
      if (res.status === 'unconfigured') {
        onNotify('Logged call attempt as unconfigured — no telecom provider active.', 'error');
      } else if (res.status === 'failed') {
        onNotify(res.error_message || 'Outbound call failed.', 'error');
      } else {
        onNotify(`Outbound call initiated via ${res.provider} (${res.to_number}).`);
      }
      await load();
      onDataChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Call request failed', 'error');
    } finally {
      setCalling(false);
    }
  };

  const exportCallsCsv = () => {
    const header = ['ID', 'Patient', 'Direction', 'Provider', 'To', 'Language', 'Status', 'Duration(s)', 'Consent', 'Started At'];
    const rows = calls.map((c) => [
      c.id, c.patient_name, c.direction, c.provider, c.to_number, c.language, c.status, c.duration_seconds, c.consent_obtained, c.started_at,
    ]);
    const csv = [header, ...rows].map((r) => r.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'carenavigator-calls.csv';
    a.click();
    URL.revokeObjectURL(url);
    onNotify('Exported call history to CSV.');
  };

  const incomingCount = calls.filter((c) => c.direction === 'inbound').length;
  const outgoingCount = calls.filter((c) => c.direction === 'outbound').length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-[#0f2942]">Call Management & Indian SIP</h2>
        <p className="text-sm text-slate-600">
          Inbound and outbound Indian mobile calling via Plivo + Pipecat + Sarvam (consented numbers only).
        </p>
      </div>

      {/* Honest Provider Status Banner */}
      <div
        className={`p-4 rounded-2xl border text-xs flex items-start gap-3 ${
          status?.configured
            ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
            : 'bg-amber-50 border-amber-200 text-amber-900'
        }`}
      >
        {status?.configured ? (
          <ShieldCheck className="w-5 h-5 text-emerald-600 shrink-0" />
        ) : (
          <AlertCircle className="w-5 h-5 text-amber-600 shrink-0" />
        )}
        <div>
          <p className="font-semibold">
            SIP Provider: {status?.sip_provider || 'none'} (
            {status?.configured ? 'Configured' : 'Awaiting External Telecom Credentials'})
          </p>
          <p className="mt-0.5 leading-relaxed">{status?.note}</p>
        </div>
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-2xl bg-[#eef5ff] border border-blue-100">
          <div className="flex items-center gap-2 text-blue-700 text-xs font-semibold">
            <PhoneCall className="w-4 h-4" /> Total Calls
          </div>
          <p className="text-2xl font-bold text-[#0f2942] mt-1">{calls.length}</p>
        </div>
        <div className="p-4 rounded-2xl bg-[#eef5ff] border border-blue-100">
          <div className="flex items-center gap-2 text-emerald-700 text-xs font-semibold">
            <PhoneIncoming className="w-4 h-4" /> Incoming Calls
          </div>
          <p className="text-2xl font-bold text-[#0f2942] mt-1">{incomingCount}</p>
        </div>
        <div className="p-4 rounded-2xl bg-[#eef5ff] border border-blue-100">
          <div className="flex items-center gap-2 text-indigo-700 text-xs font-semibold">
            <PhoneOutgoing className="w-4 h-4" /> Outgoing Calls
          </div>
          <p className="text-2xl font-bold text-[#0f2942] mt-1">{outgoingCount}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Outbound Call Form */}
        <form
          onSubmit={handleOutbound}
          className="bg-white rounded-2xl border border-blue-100 p-5 shadow-xs space-y-4 h-fit"
        >
          <h3 className="font-semibold text-[#0f2942] text-sm">Initiate Outbound Call</h3>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Patient</label>
            <select
              value={patientId}
              onChange={(e) => {
                const id = Number(e.target.value);
                setPatientId(id);
                const pt = patients.find((p) => p.id === id);
                if (pt) {
                  setToNumber(pt.phone.replace(/-/g, ''));
                  setLanguage(pt.preferred_language === 'English' ? 'English' : 'Hindi');
                }
              }}
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name} ({p.phone})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">
              Indian Mobile Number (+91)
            </label>
            <input
              required
              value={toNumber}
              onChange={(e) => setToNumber(e.target.value)}
              placeholder="+919876501001"
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Language</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value as 'Hindi' | 'English')}
              className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm bg-white"
            >
              <option value="Hindi">Hindi</option>
              <option value="English">English</option>
            </select>
          </div>
          <label className="flex items-start gap-2 text-xs text-[#1e3a5f] cursor-pointer">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-0.5"
            />
            I confirm recipient consent for AI calling & optional recording (Indian telecom compliance).
          </label>
          <button
            type="submit"
            disabled={calling || !consent}
            className="w-full py-2.5 rounded-xl bg-[#2563eb] text-white text-sm font-semibold hover:bg-blue-700 disabled:opacity-50 transition"
          >
            {calling ? 'Initiating...' : 'Place Outbound Call'}
          </button>
        </form>

        {/* Call History */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-blue-100 p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-[#0f2942] text-sm">Call History</h3>
            <div className="flex flex-wrap items-center gap-1.5">
              {(['all', 'inbound', 'outbound'] as const).map((d) => (
                <button
                  key={d}
                  onClick={() => setDirFilter(d)}
                  className={`px-3 py-1 rounded-full text-xs font-medium border capitalize ${
                    dirFilter === d
                      ? 'bg-[#2563eb] text-white border-[#2563eb]'
                      : 'bg-white text-[#1e3a5f] border-blue-100'
                  }`}
                >
                  {d}
                </button>
              ))}
              {calls.length > 0 && (
                <button
                  onClick={exportCallsCsv}
                  className="px-3 py-1 rounded-full text-xs font-semibold bg-[#eef5ff] text-blue-700 border border-blue-200 hover:bg-blue-100"
                >
                  Export CSV
                </button>
              )}
            </div>
          </div>

          {calls.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-500">
              No calls logged yet. Use the form on the left to test outbound call validation & provider checks.
            </div>
          ) : (
            <div className="space-y-3">
              {calls.map((c) => (
                <div key={c.id} className="p-4 rounded-xl bg-[#f8fbff] border border-blue-100 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-sm font-semibold text-[#0f2942]">
                      {c.patient_name}{' '}
                      <span className="text-xs font-normal text-slate-500">
                        • {c.direction.toUpperCase()} • {c.to_number}
                      </span>
                    </div>
                    <StatusBadge value={c.status === 'unconfigured' ? 'Pending' : c.status} />
                  </div>
                  <p className="text-xs text-[#1e3a5f]">{c.summary || 'No summary yet.'}</p>
                  <div className="text-[11px] text-slate-500 flex flex-wrap gap-3">
                    <span>Provider: {c.provider}</span>
                    <span>Duration: {c.duration_seconds}s</span>
                    <span>Consent: {c.consent_obtained ? 'Verified' : 'Missing'}</span>
                    <span>{new Date(c.started_at).toLocaleString()}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

