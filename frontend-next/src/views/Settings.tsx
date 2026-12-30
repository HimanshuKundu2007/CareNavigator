import React, { useEffect, useState } from 'react';
import { Bot, Database, KeyRound, RotateCcw, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { AppSettings, StaffUser } from '../types';

interface SettingsProps {
  staffUser: StaffUser | null;
  onRequestLogin: () => void;
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const Settings: React.FC<SettingsProps> = ({
  staffUser,
  onRequestLogin,
  onDataChanged,
  onNotify,
}) => {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [resetting, setResetting] = useState(false);

  const load = async () => {
    try {
      setSettings(await api.getSettings());
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load settings', 'error');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleReset = async () => {
    if (!staffUser || staffUser.role !== 'admin') {
      onNotify('Admin sign-in required to reset demo data.', 'error');
      onRequestLogin();
      return;
    }
    setResetting(true);
    try {
      await api.resetDemo();
      onNotify('Demo database reset to fresh fictional records.');
      onDataChanged();
      await load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Reset refused', 'error');
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-2xl font-bold text-[#0f2942]">Settings & System Status</h2>
        <p className="text-sm text-slate-600">Configuration, AI engine status, safety rules, and admin controls.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <KeyRound className="w-4 h-4 text-blue-600" />
            Google Gemini & LangGraph Agent
          </div>
          <p className="text-xs text-[#1e3a5f]">
            Gemini:{' '}
            <strong className={settings?.gemini_configured ? 'text-emerald-700' : 'text-amber-700'}>
              {settings?.gemini_configured ? 'Configured (Live Gemini Mode)' : 'Not Configured (Demo Workflow Mode)'}
            </strong>
          </p>
          <p className="text-xs text-slate-500">Model: {settings?.gemini_model || 'gemini-3.5-flash-lite'}</p>
          <p className="text-xs text-slate-500">
            Orchestrator: {settings?.orchestrator?.mode || 'langgraph'}
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <Database className="w-4 h-4 text-blue-600" />
            Database & APScheduler
          </div>
          <p className="text-xs text-[#1e3a5f]">Database: {settings?.database || 'Detecting...'}</p>
          <p className="text-xs text-slate-500">
            Supabase Env: {settings?.supabase_configured ? 'Configured' : 'Not Configured'}
          </p>
          <p className="text-xs text-slate-500">
            Scheduler: {settings?.scheduler?.mode || 'apscheduler_background'}
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <Bot className="w-4 h-4 text-blue-600" />
            Voice Stack (Whisper STT + Web Speech TTS)
          </div>
          <p className="text-xs text-slate-500">{settings?.voice_stack}</p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <KeyRound className="w-4 h-4 text-blue-600" />
            Indian Telephony (Plivo + Pipecat + Sarvam)
          </div>
          <p className="text-xs text-[#1e3a5f]">
            Provider: <strong>{settings?.sip_provider || 'none'}</strong> —{' '}
            <strong className={settings?.telephony_configured ? 'text-emerald-700' : 'text-amber-700'}>
              {settings?.telephony_configured ? 'Ready' : 'Awaiting Credentials'}
            </strong>
          </p>
          <p className="text-xs text-slate-500">
            Calls are strictly blocked for opted-out or non-consented numbers.
          </p>
        </div>
      </div>

      <div className="p-5 rounded-2xl bg-[#eef5ff] border border-blue-100 space-y-2">
        <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          Safety & Administrative Scope
        </div>
        <p className="text-xs text-[#1e3a5f] leading-relaxed">
          {settings?.safety_policy ||
            'Administrative assistance only — no medical diagnosis, prescriptions, or treatment advice. For emergencies call 108 / 112.'}
        </p>
      </div>

      <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <Bot className="w-4 h-4 text-blue-600" />
            Reset Demo Database (Admin Only)
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Protected by admin JWT auth and refuses to run on PostgreSQL unless{' '}
            <code className="bg-blue-50 px-1 rounded">ALLOW_POSTGRES_DEMO_RESET=true</code> is explicitly set.
          </p>
        </div>
        <button
          onClick={handleReset}
          disabled={resetting}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-600 text-white text-sm font-medium hover:bg-amber-700 disabled:opacity-50 transition"
        >
          <RotateCcw className={`w-4 h-4 ${resetting ? 'animate-spin' : ''}`} />
          {resetting ? 'Resetting...' : staffUser?.role === 'admin' ? 'Reset Demo Database' : 'Sign In as Admin to Reset'}
        </button>
      </div>
    </div>
  );
};
