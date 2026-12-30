import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CalendarCheck,
  CalendarClock,
  CheckCircle2,
  Clock,
  Mic,
  RefreshCw,
  Ticket,
  Users,
} from 'lucide-react';
import { api } from '../services/api';
import type { DashboardData, PageId } from '../types';
import { StatusBadge } from '../components/StatusBadge';

interface OverviewProps {
  onNavigate: (page: PageId) => void;
  refreshTick: number;
}

const CHART_COLORS: Record<string, string> = {
  Confirmed: 'bg-emerald-500',
  Rescheduled: 'bg-blue-600',
  Pending: 'bg-amber-400',
  'Reschedule Requested': 'bg-indigo-500',
  'Verification Pending': 'bg-purple-500',
  Cancelled: 'bg-rose-400',
  Completed: 'bg-teal-500',
};

export const Overview: React.FC<OverviewProps> = ({ onNavigate, refreshTick }) => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [dbLabel, setDbLabel] = useState<string>('database');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, settings] = await Promise.all([api.getDashboard(), api.getSettings()]);
      setData(res);
      setDbLabel(settings.database);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [refreshTick]);

  if (loading && !data) {
    return (
      <div className="p-8 text-center text-sm text-slate-500">Loading live dashboard metrics...</div>
    );
  }

  if (error || !data) {
    return (
      <div className="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-center justify-between">
        <span className="flex items-center gap-2">
          <AlertCircle className="w-4 h-4" />
          {error || 'Unable to load dashboard'}
        </span>
        <button onClick={load} className="px-3 py-1.5 rounded-lg bg-white border border-rose-200 font-medium">
          Retry
        </button>
      </div>
    );
  }

  const statCards = [
    { label: 'Total Patients', value: data.metrics.total_patients, icon: Users, color: 'text-blue-700 bg-blue-100/70' },
    { label: 'Upcoming Appts', value: data.metrics.upcoming_appointments, icon: CalendarClock, color: 'text-sky-700 bg-sky-100/70' },
    { label: 'Confirmed', value: data.metrics.confirmed_appointments, icon: CheckCircle2, color: 'text-emerald-700 bg-emerald-100/70' },
    { label: 'Pending Reminders', value: data.metrics.pending_reminders ?? 0, icon: Clock, color: 'text-amber-700 bg-amber-100/70' },
    { label: 'Calls (In / Out)', value: `${data.metrics.incoming_calls ?? 0} / ${data.metrics.outgoing_calls ?? 0}`, icon: Mic, color: 'text-indigo-700 bg-indigo-100/70' },
    { label: 'Nurse Escalations', value: data.metrics.open_care_tickets, icon: Ticket, color: 'text-rose-700 bg-rose-100/70' },
  ];

  const totalForChart = Math.max(
    1,
    data.status_breakdown.reduce((sum, item) => sum + item.count, 0)
  );

  return (
    <div className="space-y-6">
      {/* Sleek Hero Banner matching CareBot */}
      <div className="rounded-3xl bg-gradient-to-r from-[#0b2545] via-[#134074] to-[#2563eb] text-white p-6 lg:p-7 shadow-md flex flex-wrap items-center justify-between gap-4 relative overflow-hidden">
        <div className="relative z-10 max-w-xl">
          <p className="text-[11px] font-semibold uppercase tracking-widest text-sky-300">
            Smarter Follow-ups. Better Care.
          </p>
          <h2 className="text-2xl lg:text-3xl font-bold mt-1">Overview Dashboard</h2>
          <p className="text-sm text-blue-100 mt-1.5">
            Live hospital follow-up metrics from <strong>{dbLabel}</strong> • Orchestrated with LangGraph & Gemini.
          </p>
        </div>
        <div className="relative z-10 flex flex-wrap items-center gap-2.5">
          <button
            onClick={load}
            className="inline-flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 border border-white/20 text-sm font-medium text-white backdrop-blur-sm transition"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            onClick={() => onNavigate('assistant')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white text-[#0f2942] text-sm font-semibold hover:bg-blue-50 shadow-sm transition"
          >
            <Mic className="w-4 h-4 text-blue-600" />
            Start Mrs. Patil Demo
          </button>
        </div>
      </div>

      {/* Real-Data Operational Impact Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          {
            label: 'Confirmation Rate',
            value: `${data.metrics.total_appointments > 0 ? Math.round((data.metrics.confirmed_appointments / data.metrics.total_appointments) * 100) : 0}%`,
            sub: `${data.metrics.confirmed_appointments} of ${data.metrics.total_appointments} appointments`,
          },
          {
            label: 'Reschedules Tracked',
            value: String(data.metrics.rescheduling_requests),
            sub: 'Live database count',
          },
          {
            label: 'Reminders Pending',
            value: String(data.metrics.pending_reminders ?? 0),
            sub: 'Managed by APScheduler',
          },
          {
            label: 'Escalations Open',
            value: String(data.metrics.open_care_tickets),
            sub: 'Never auto-closed',
          },
        ].map((kpi) => (
          <div key={kpi.label} className="px-4 py-3.5 rounded-2xl bg-white border border-blue-100 shadow-xs">
            <p className="text-[11px] font-semibold text-blue-700 uppercase tracking-wide">{kpi.label}</p>
            <p className="text-xl font-bold text-[#0f2942] mt-0.5">{kpi.value}</p>
            <p className="text-[11px] text-slate-500">{kpi.sub}</p>
          </div>
        ))}
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="p-4 rounded-2xl bg-[#eef5ff] border border-blue-100 hover:border-blue-200 transition"
            >
              <div className={`w-9 h-9 rounded-xl flex items-center justify-center mb-3 ${card.color}`}>
                <Icon className="w-4 h-4" />
              </div>
              <p className="text-2xl font-bold text-[#0f2942]">{card.value}</p>
              <p className="text-xs font-medium text-[#1e3a5f]/80 mt-0.5">{card.label}</p>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Upcoming Appointments */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-blue-100 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-[#0f2942]">Upcoming Appointments</h3>
            <button
              onClick={() => onNavigate('appointments')}
              className="text-xs font-semibold text-blue-600 hover:text-blue-800"
            >
              Manage all →
            </button>
          </div>
          {data.upcoming_appointments.length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">No upcoming appointments scheduled.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs font-semibold text-slate-500 border-b border-blue-50">
                    <th className="pb-2.5">Patient</th>
                    <th className="pb-2.5">Department / Doctor</th>
                    <th className="pb-2.5">Schedule</th>
                    <th className="pb-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-blue-50">
                  {data.upcoming_appointments.map((a) => (
                    <tr key={a.id} className="hover:bg-[#f8fbff]">
                      <td className="py-3 font-medium text-[#0f2942]">{a.patient_name}</td>
                      <td className="py-3">
                        <div className="text-[#0f2942]">{a.department}</div>
                        <div className="text-xs text-slate-500">{a.doctor_name}</div>
                      </td>
                      <td className="py-3 text-[#1e3a5f]">
                        {a.appointment_date}, {a.appointment_time}
                      </td>
                      <td className="py-3">
                        <StatusBadge value={a.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Appointment Status Chart */}
        <div className="bg-white rounded-2xl border border-blue-100 p-5 shadow-xs">
          <h3 className="font-semibold text-[#0f2942] mb-4">Appointment Status Breakdown</h3>
          {data.status_breakdown.length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">No appointment data yet.</p>
          ) : (
            <div className="space-y-4">
              {data.status_breakdown.map((item) => {
                const pct = Math.round((item.count / totalForChart) * 100);
                const bar = CHART_COLORS[item.status] || 'bg-blue-400';
                return (
                  <div key={item.status}>
                    <div className="flex items-center justify-between text-xs font-medium mb-1.5">
                      <span className="text-[#1e3a5f]">{item.status}</span>
                      <span className="text-slate-600">
                        {item.count} ({pct}%)
                      </span>
                    </div>
                    <div className="w-full h-2.5 bg-[#eef5ff] rounded-full overflow-hidden">
                      <div className={`h-full rounded-full transition-all duration-500 ${bar}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pending Follow-ups */}
        <div className="bg-white rounded-2xl border border-blue-100 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-[#0f2942]">Pending Nurse Follow-ups</h3>
            <button
              onClick={() => onNavigate('nurse')}
              className="text-xs font-semibold text-blue-600 hover:text-blue-800"
            >
              Open Nurse Dashboard →
            </button>
          </div>
          {data.pending_followups.length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">All follow-up tickets are resolved.</p>
          ) : (
            <div className="space-y-3">
              {data.pending_followups.map((t) => (
                <div key={t.id} className="p-3.5 rounded-xl bg-[#f5f9ff] border border-blue-100">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-[#0f2942]">
                        {t.patient_name} <span className="font-normal text-slate-500">• {t.ticket_type}</span>
                      </p>
                      <p className="text-xs text-[#1e3a5f] mt-1">{t.issue}</p>
                    </div>
                    <StatusBadge value={t.priority} />
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>Assigned: {t.assigned_staff}</span>
                    <span>Due: {t.deadline}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Activity */}
        <div className="bg-white rounded-2xl border border-blue-100 p-5 shadow-xs">
          <h3 className="font-semibold text-[#0f2942] mb-4">Recent Audit Activity</h3>
          <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
            {data.recent_activity.map((log) => (
              <div key={log.id} className="flex gap-3 p-3 rounded-xl bg-[#f8fbff] border border-blue-50">
                <div className="w-2 h-2 rounded-full bg-[#2563eb] mt-1.5 shrink-0" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-blue-700">{log.action}</span>
                    <span className="text-[11px] text-slate-400">
                      {new Date(log.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                  <p className="text-xs text-[#1e3a5f] mt-0.5 leading-relaxed">{log.description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

