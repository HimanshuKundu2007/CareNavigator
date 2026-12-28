import React, { useEffect, useState } from 'react';
import { Bot, Database, KeyRound, RotateCcw, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { AppSettings } from '../types';

interface SettingsProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const Settings: React.FC<SettingsProps> = ({ onDataChanged, onNotify }) => {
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
    setResetting(true);
    try {
      await api.resetDemo();
      onNotify('Demo database reset to fresh fictional records (Mrs. Patil Monday 10 AM ready).');
      onDataChanged();
      await load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Reset failed', 'error');
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-2xl font-bold text-[#0f2942]">Settings & System Status</h2>
        <p className="text-sm text-slate-600">Configuration, AI engine status, safety rules, and demo controls.</p>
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
          <p className="text-xs text-slate-500">Model: {settings?.gemini_model || 'gemini-2.5-flash'}</p>
          <p className="text-xs text-slate-500">
            Orchestrator: {settings?.orchestrator?.mode || 'stategraph_compatible_runner'}
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <Database className="w-4 h-4 text-blue-600" />
            Supabase & APScheduler
          </div>
          <p className="text-xs text-[#1e3a5f]">Database: {settings?.database || 'SQLite (Local Dev)'}</p>
          <p className="text-xs text-slate-500">
            Supabase Env: {settings?.supabase_configured ? 'Configured' : 'Awaiting SUPABASE_URL / ANON_KEY'}
          </p>
          <p className="text-xs text-slate-500">
            Scheduler: {settings?.scheduler?.mode || 'manual_and_api_trigger'}
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <Bot className="w-4 h-4 text-blue-600" />
            LiveKit Voice AI
          </div>
          <p className="text-xs text-[#1e3a5f]">
            LiveKit:{' '}
            <strong className={settings?.livekit_configured ? 'text-emerald-700' : 'text-amber-700'}>
              {settings?.livekit_configured ? 'Configured' : 'Browser Web Speech Fallback Active'}
            </strong>
          </p>
          <p className="text-xs text-slate-500">{settings?.voice_stack}</p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs space-y-2">
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <KeyRound className="w-4 h-4 text-blue-600" />
            Indian SIP Telephony (Plivo / Exotel)
          </div>
          <p className="text-xs text-[#1e3a5f]">
            Provider: <strong>{settings?.sip_provider || 'none'}</strong> —{' '}
            <strong className={settings?.telephony_configured ? 'text-emerald-700' : 'text-amber-700'}>
              {settings?.telephony_configured ? 'Ready' : 'Awaiting Credentials'}
            </strong>
          </p>
          <p className="text-xs text-slate-500">
            Set <code className="bg-blue-50 px-1 rounded">SIP_PROVIDER</code> in <code className="bg-blue-50 px-1 rounded">backend/.env</code> to enable real +91 calls.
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
            'Administrative assistance only — no medical diagnosis, prescriptions, or treatment advice. Emergency or symptom mentions trigger an approved safety message and a priority nurse ticket.'}
        </p>
      </div>

      <div className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-[#0f2942] font-semibold text-sm">
            <Bot className="w-4 h-4 text-blue-600" />
            Reset Hackathon Demo Data
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Restores Mrs. Patil (Cardiology, Monday 10:00 AM), Mr. Sharma, Mrs. Verma, and opens Tuesday 11:00 AM slot.
          </p>
        </div>
        <button
          onClick={handleReset}
          disabled={resetting}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-600 text-white text-sm font-medium hover:bg-amber-700 disabled:opacity-50 transition"
        >
          <RotateCcw className={`w-4 h-4 ${resetting ? 'animate-spin' : ''}`} />
          {resetting ? 'Resetting...' : 'Reset Demo Database'}
        </button>
      </div>
    </div>
  );
};

