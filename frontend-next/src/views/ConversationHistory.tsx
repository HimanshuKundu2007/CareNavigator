import React, { useEffect, useState } from 'react';
import { GitBranch, MessageSquare, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import type { AgentTrace, AuditLog, Conversation } from '../types';
import { StatusBadge } from '../components/StatusBadge';

interface ConversationHistoryProps {
  onNotify: (msg: string, type?: 'success' | 'error') => void;
  refreshTick: number;
}

const NODE_COLORS: Record<string, string> = {
  intake: 'bg-sky-50 text-sky-700 border-sky-200',
  permission_check: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  appointment: 'bg-blue-50 text-blue-700 border-blue-200',
  replan_slot: 'bg-amber-50 text-amber-800 border-amber-200',
  information: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  reminder: 'bg-purple-50 text-purple-700 border-purple-200',
  verification: 'bg-violet-50 text-violet-700 border-violet-200',
  escalation: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const ConversationHistory: React.FC<ConversationHistoryProps> = ({ onNotify, refreshTick }) => {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [traces, setTraces] = useState<AgentTrace[]>([]);
  const [tab, setTab] = useState<'transcripts' | 'traces' | 'audit'>('transcripts');
  const [selected, setSelected] = useState<Conversation | null>(null);

  const load = async () => {
    try {
      const [cRes, aRes, tRes] = await Promise.all([
        api.getConversations(),
        api.getAuditLogs(100),
        api.getTraces(120),
      ]);
      setConversations(cRes);
      setAuditLogs(aRes);
      setTraces(tRes);
      if (cRes.length > 0 && !selected) setSelected(cRes[0]);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load history', 'error');
    }
  };

  useEffect(() => {
    load();
  }, [refreshTick]);

  const handleDelete = async (id: number) => {
    try {
      await api.deleteConversation(id);
      onNotify(`Deleted conversation #${id}`);
      if (selected?.id === id) setSelected(null);
      await load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to delete conversation', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">Conversation History, Traces & Audit Log</h2>
          <p className="text-sm text-slate-600">Full transcripts, LangGraph node traces, and verified database audit logs.</p>
        </div>
        <div className="flex rounded-xl bg-white border border-blue-100 p-1">
          <button
            onClick={() => setTab('transcripts')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              tab === 'transcripts' ? 'bg-[#2563eb] text-white' : 'text-[#1e3a5f]'
            }`}
          >
            Transcripts ({conversations.length})
          </button>
          <button
            onClick={() => setTab('traces')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition inline-flex items-center gap-1 ${
              tab === 'traces' ? 'bg-[#2563eb] text-white' : 'text-[#1e3a5f]'
            }`}
          >
            <GitBranch className="w-3.5 h-3.5" />
            Agent Traces ({traces.length})
          </button>
          <button
            onClick={() => setTab('audit')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              tab === 'audit' ? 'bg-[#2563eb] text-white' : 'text-[#1e3a5f]'
            }`}
          >
            Audit Log ({auditLogs.length})
          </button>
        </div>
      </div>

      {tab === 'transcripts' ? (
        conversations.length === 0 ? (
          <div className="p-10 rounded-2xl bg-white border border-blue-100 text-center text-sm text-slate-500">
            No conversations recorded yet. Start one in the AI Voice Assistant page.
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="space-y-2.5 max-h-[600px] overflow-y-auto pr-1">
              {conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => setSelected(c)}
                  className={`p-4 rounded-2xl border cursor-pointer transition ${
                    selected?.id === c.id
                      ? 'bg-[#eef5ff] border-blue-300 shadow-xs'
                      : 'bg-white border-blue-100 hover:bg-[#f8fbff]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-[#0f2942]">{c.patient_name}</p>
                      <p className="text-xs text-slate-500">Session #{c.id} • {c.language}</p>
                    </div>
                    <StatusBadge value={c.status} />
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                    <span>{new Date(c.created_at).toLocaleString()}</span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(c.id);
                      }}
                      className="p-1 text-rose-500 hover:bg-rose-50 rounded"
                      title="Delete conversation"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="lg:col-span-2 bg-white rounded-2xl border border-blue-100 p-5 shadow-xs min-h-[420px]">
              {!selected ? (
                <div className="h-full flex items-center justify-center text-sm text-slate-500">
                  <MessageSquare className="w-5 h-5 mr-2 text-blue-400" />
                  Select a conversation to view transcript.
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="flex items-center justify-between pb-3 border-b border-blue-50">
                    <div>
                      <h3 className="font-semibold text-[#0f2942]">
                        {selected.patient_name} — Session #{selected.id}
                      </h3>
                      <p className="text-xs text-slate-500">
                        Language: {selected.language} • Last node: {selected.active_agent || 'intake'}
                      </p>
                    </div>
                    <StatusBadge value={selected.status} />
                  </div>

                  <div className="space-y-3 max-h-[480px] overflow-y-auto pr-1">
                    {selected.messages.map((m, i) => (
                      <div
                        key={i}
                        className={`p-3 rounded-xl text-sm border ${
                          m.role === 'patient'
                            ? 'bg-blue-50/70 border-blue-200 ml-8'
                            : 'bg-[#f8fbff] border-blue-100 mr-8'
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px] font-semibold text-blue-700 mb-1">
                          <span>{m.role === 'patient' ? selected.patient_name : m.agent || 'CareNavigator AI'}</span>
                          <span className="text-slate-400 font-normal">{m.timestamp}</span>
                        </div>
                        <p className="text-[#0f2942]">{m.text}</p>
                        {m.action_taken && (
                          <p className="mt-1 text-[11px] text-emerald-700 font-medium">Action: {m.action_taken}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )
      ) : tab === 'traces' ? (
        <div className="bg-white rounded-2xl border border-blue-100 shadow-xs overflow-hidden">
          {traces.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-500">
              No LangGraph traces yet. Send a message in AI Voice Assistant to see live node transitions.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-[#f5f9ff] border-b border-blue-100">
                  <tr className="text-left text-xs font-semibold text-[#1e3a5f]">
                    <th className="px-5 py-3">Time</th>
                    <th className="px-5 py-3">Session</th>
                    <th className="px-5 py-3">LangGraph Node</th>
                    <th className="px-5 py-3">Intent</th>
                    <th className="px-5 py-3">Output Summary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-blue-50">
                  {traces.map((tr) => {
                    const nodeCls = NODE_COLORS[tr.node_name] || 'bg-slate-50 text-slate-700 border-slate-200';
                    return (
                      <tr key={tr.id} className="hover:bg-[#f8fbff]">
                        <td className="px-5 py-3 text-xs text-slate-500 whitespace-nowrap">
                          {new Date(tr.created_at).toLocaleTimeString()}
                        </td>
                        <td className="px-5 py-3 text-xs font-mono text-slate-600">
                          {tr.session_id ? `#${tr.session_id}` : '—'}
                        </td>
                        <td className="px-5 py-3">
                          <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold border ${nodeCls}`}>
                            {tr.node_name}
                          </span>
                        </td>
                        <td className="px-5 py-3 text-xs font-mono text-blue-700">{tr.intent || '—'}</td>
                        <td className="px-5 py-3 text-xs text-[#1e3a5f]">{tr.output_summary || tr.input_summary || '—'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-blue-100 shadow-xs overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-[#f5f9ff] border-b border-blue-100">
                <tr className="text-left text-xs font-semibold text-[#1e3a5f]">
                  <th className="px-5 py-3">Time</th>
                  <th className="px-5 py-3">Action</th>
                  <th className="px-5 py-3">Patient</th>
                  <th className="px-5 py-3">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-blue-50">
                {auditLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#f8fbff]">
                    <td className="px-5 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3">
                      <span className="text-xs font-semibold px-2 py-0.5 rounded bg-blue-50 text-blue-700">
                        {log.action}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-[#1e3a5f]">{log.patient_name || '—'}</td>
                    <td className="px-5 py-3 text-xs text-[#1e3a5f]">{log.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
