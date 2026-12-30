import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Mic,
  MicOff,
  PhoneCall,
  PhoneOff,
  Send,
  ShieldAlert,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { api } from '../services/api';
import { useSpeech } from '../hooks/useSpeech';
import type { ConversationMessage, Patient, WhisperStatus } from '../types';
import { VoiceWaveform } from '../components/VoiceWaveform';
import { StatusBadge } from '../components/StatusBadge';

interface VoiceAssistantProps {
  onDataChanged: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const VoiceAssistant: React.FC<VoiceAssistantProps> = ({ onDataChanged, onNotify }) => {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState<number>(0);
  const [language, setLanguage] = useState<'Hindi' | 'English'>('Hindi');
  const [voiceEnabled, setVoiceEnabled] = useState(true);

  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [activeAgent, setActiveAgent] = useState<string>('Intake Agent');
  const [engine, setEngine] = useState<string>('');
  const [engineNotice, setEngineNotice] = useState<string | null>(null);
  const [whisperStatus, setWhisperStatus] = useState<WhisperStatus | null>(null);
  const [suggestedReplies, setSuggestedReplies] = useState<string[]>([]);
  const [safetyAlertActive, setSafetyAlertActive] = useState(false);

  const [textInput, setTextInput] = useState('');
  const [sending, setSending] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const speech = useSpeech(language);

  useEffect(() => {
    api
      .getPatients()
      .then((list) => {
        setPatients(list);
        const patil = list.find((p) => p.full_name.toLowerCase().includes('patil'));
        const first = patil || list[0];
        if (first) {
          setSelectedPatientId(first.id);
          setLanguage(first.preferred_language === 'English' ? 'English' : 'Hindi');
        }
      })
      .catch((err) => setApiError(err instanceof Error ? err.message : 'Failed to load patients'));

    api
      .getSettings()
      .then((s) => {
        setEngine(s.ai_engine);
        if (!s.gemini_configured) {
          setEngineNotice('Demo workflow mode active — add GEMINI_API_KEY in backend/.env for live Gemini API.');
        }
      })
      .catch(() => {});

    api
      .getWhisperStatus()
      .then((ws) => setWhisperStatus(ws))
      .catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const sendMessage = async (text: string, convIdOverride?: number) => {
    const clean = text.trim();
    const targetConvId = convIdOverride ?? conversationId;
    if (!clean || !targetConvId || !selectedPatientId) return;

    setSending(true);
    setApiError(null);
    setTextInput('');
    try {
      const res = await api.sendAssistantMessage({
        conversation_id: targetConvId,
        patient_id: selectedPatientId,
        message: clean,
        language,
      });
      setMessages(res.messages);
      setActiveAgent(res.active_agent);
      setEngine(res.engine);
      setEngineNotice(res.engine_notice || null);
      setSuggestedReplies(res.suggested_replies || []);
      setSafetyAlertActive(res.safety_alert);

      if (res.appointment_updated || res.ticket_created) {
        onDataChanged();
        if (res.appointment_updated) {
          onNotify(res.action_taken || 'Appointment updated in database.');
        } else if (res.ticket_created) {
          onNotify(res.action_taken || 'Nurse care ticket created.');
        }
      }

      if (voiceEnabled && res.reply) {
        speech.speak(res.reply, language);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Backend failed to generate a response.';
      setApiError(msg);
      onNotify(msg, 'error');
    } finally {
      setSending(false);
    }
  };

  const handleStart = async () => {
    if (!selectedPatientId) return;
    setApiError(null);
    setSafetyAlertActive(false);
    speech.setSpeechError(null);
    try {
      const res = await api.startAssistant(selectedPatientId, language);
      setConversationId(res.conversation_id);
      setMessages(res.messages);
      setActiveAgent(res.active_agent);
      setEngine(res.engine);
      setEngineNotice(res.engine_notice || null);
      setSuggestedReplies(res.suggested_replies || []);
      onDataChanged();
      if (voiceEnabled && res.reply) {
        speech.speak(res.reply, language);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to start conversation';
      setApiError(msg);
      onNotify(msg, 'error');
    }
  };

  const handleEnd = async () => {
    speech.stopListening();
    speech.stopSpeaking();
    if (!conversationId) return;
    try {
      await api.endAssistant(conversationId);
      setConversationId(null);
      setSuggestedReplies([]);
      onDataChanged();
      onNotify('Conversation ended and saved to history.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to end conversation', 'error');
    }
  };

  const handleMicToggle = () => {
    if (!conversationId) {
      onNotify('Click "Start Conversation" first.', 'error');
      return;
    }
    if (speech.isListening) {
      speech.stopListening();
    } else {
      speech.startListening((transcript) => {
        sendMessage(transcript);
      });
    }
  };

  const selectedPatient = patients.find((p) => p.id === selectedPatientId);

  const micLabel =
    speech.micPermission === 'granted'
      ? 'Mic Allowed'
      : speech.micPermission === 'denied'
      ? 'Mic Denied'
      : speech.micPermission === 'unsupported'
      ? 'Mic Unsupported (Use Text)'
      : 'Mic Prompt Pending';

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">AI Voice Assistant</h2>
          <p className="text-sm text-slate-600">
            Speak in Hindi, English, or Hinglish to confirm, reschedule, verify visits, or reach a nurse.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border ${
              engine === 'gemini'
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-blue-50 text-blue-700 border-blue-200'
            }`}
          >
            <Bot className="w-3.5 h-3.5" />
            {engine === 'gemini' ? 'Gemini API Live' : 'Demo Workflow Engine'}
          </span>
          <button
            onClick={() => {
              if (voiceEnabled) speech.stopSpeaking();
              setVoiceEnabled((v) => !v);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-blue-200 text-xs font-medium text-[#1e3a5f] hover:bg-[#eef5ff]"
          >
            {voiceEnabled ? <Volume2 className="w-3.5 h-3.5 text-blue-600" /> : <VolumeX className="w-3.5 h-3.5 text-slate-400" />}
            {voiceEnabled ? 'AI Voice On' : 'Muted'}
          </button>
        </div>
      </div>

      {engineNotice && (
        <div className="p-3 rounded-xl bg-[#eef5ff] border border-blue-200 text-xs text-[#1e3a5f] flex items-center gap-2">
          <Bot className="w-4 h-4 text-blue-600 shrink-0" />
          <span>{engineNotice}</span>
        </div>
      )}

      {safetyAlertActive && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-300 text-rose-900 text-xs flex items-start gap-2.5">
          <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Safety Alert Triggered — Priority Nurse Ticket Created</p>
            <p className="mt-0.5">
              CareNavigator does not provide medical diagnosis or emergency care. A nurse alert has been logged.
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Control Panel */}
        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-blue-100 p-5 shadow-xs space-y-4">
            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1.5">Select Patient</label>
              <select
                value={selectedPatientId}
                disabled={Boolean(conversationId)}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelectedPatientId(id);
                  const pt = patients.find((p) => p.id === id);
                  if (pt) setLanguage(pt.preferred_language === 'English' ? 'English' : 'Hindi');
                }}
                className="w-full px-3.5 py-2.5 rounded-xl border border-blue-200 text-sm bg-white disabled:bg-slate-50"
              >
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name} — {p.assigned_clinic} ({p.preferred_language})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#1e3a5f] mb-1.5">Language</label>
              <div className="grid grid-cols-2 gap-2">
                {(['Hindi', 'English'] as const).map((lang) => (
                  <button
                    key={lang}
                    onClick={() => setLanguage(lang)}
                    className={`py-2 rounded-xl text-sm font-medium border transition ${
                      language === lang
                        ? 'bg-[#2563eb] text-white border-[#2563eb]'
                        : 'bg-[#eef5ff] text-[#1e3a5f] border-blue-100 hover:bg-blue-100'
                    }`}
                  >
                    {lang === 'Hindi' ? 'Hindi (हिन्दी)' : 'English'}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 pt-1">
              {!conversationId ? (
                <button
                  onClick={handleStart}
                  disabled={!selectedPatientId}
                  className="col-span-2 inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-[#2563eb] text-white text-sm font-semibold hover:bg-blue-700 shadow-sm transition disabled:opacity-50"
                >
                  <PhoneCall className="w-4 h-4" />
                  Start Conversation
                </button>
              ) : (
                <button
                  onClick={handleEnd}
                  className="col-span-2 inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-rose-600 text-white text-sm font-semibold hover:bg-rose-700 shadow-sm transition"
                >
                  <PhoneOff className="w-4 h-4" />
                  End Conversation
                </button>
              )}
            </div>
          </div>

          {/* Live Voice Status Card */}
          <div className="bg-[#eef5ff] rounded-2xl border border-blue-100 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[#0f2942]">Voice Status</span>
              <span
                className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${
                  speech.micPermission === 'granted'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : speech.micPermission === 'denied' || speech.micPermission === 'unsupported'
                    ? 'bg-rose-50 text-rose-700 border-rose-200'
                    : 'bg-white text-slate-600 border-blue-100'
                }`}
              >
                {micLabel}
              </span>
            </div>

            <VoiceWaveform
              levels={speech.audioLevels}
              isListening={speech.isListening}
              isSpeaking={speech.isSpeaking}
            />

            <div className="flex items-center justify-between text-xs font-medium">
              <span className={speech.isListening ? 'text-rose-600 flex items-center gap-1.5' : 'text-slate-500'}>
                <span className={`w-2 h-2 rounded-full ${speech.isListening ? 'bg-rose-500 animate-pulse' : 'bg-slate-300'}`} />
                {speech.isListening ? 'Listening...' : 'Mic Idle'}
              </span>
              <span className={speech.isSpeaking ? 'text-blue-700 flex items-center gap-1.5' : 'text-slate-500'}>
                <span className={`w-2 h-2 rounded-full ${speech.isSpeaking ? 'bg-blue-600 animate-pulse' : 'bg-slate-300'}`} />
                {speech.isSpeaking ? 'AI Speaking...' : 'AI Silent'}
              </span>
            </div>

            <button
              onClick={handleMicToggle}
              disabled={!conversationId || sending}
              className={`w-full inline-flex items-center justify-center gap-2 py-3 rounded-xl text-sm font-semibold transition disabled:opacity-45 ${
                speech.isListening
                  ? 'bg-rose-600 text-white hover:bg-rose-700'
                  : 'bg-white text-[#0f2942] border border-blue-200 hover:bg-blue-50'
              }`}
            >
              {speech.isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4 text-blue-600" />}
              {speech.isListening ? 'Stop Listening' : 'Speak Now (Microphone)'}
            </button>

            {speech.interimTranscript && (
              <div className="p-2.5 rounded-lg bg-white border border-blue-100 text-xs text-[#1e3a5f]">
                <span className="font-semibold text-blue-600">Hearing: </span>
                {speech.interimTranscript}
              </div>
            )}

            {speech.speechError && (
              <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 flex items-start gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{speech.speechError}</span>
              </div>
            )}

            {whisperStatus && (
              <div className="p-2.5 rounded-lg bg-white border border-blue-100 text-[11px] text-[#1e3a5f]">
                <strong>Whisper STT:</strong>{' '}
                {whisperStatus.whisper_installed ? `Ready (${whisperStatus.backend})` : 'Not installed (Browser mic / text fallback active)'}
              </div>
            )}
          </div>

          {/* Active Agent Card */}
          <div className="bg-white rounded-2xl border border-blue-100 p-4 text-xs">
            <p className="text-slate-500 font-medium">Current Logical Agent</p>
            <p className="text-sm font-bold text-[#0f2942] mt-0.5">{activeAgent}</p>
            {selectedPatient && (
              <p className="text-slate-500 mt-1">
                Patient: <span className="text-[#1e3a5f] font-medium">{selectedPatient.full_name}</span>
              </p>
            )}
          </div>
        </div>

        {/* Right Live Transcript Panel */}
        <div className="lg:col-span-2 flex flex-col bg-white rounded-2xl border border-blue-100 shadow-xs overflow-hidden min-h-[540px] max-h-[700px]">
          <div className="px-5 py-3.5 border-b border-blue-50 bg-[#f8fbff] flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-[#0f2942]">Live Conversation Transcript</h3>
              <p className="text-[11px] text-slate-500">
                {conversationId ? `Session #${conversationId} • Saved to database` : 'Press Start Conversation to begin'}
              </p>
            </div>
            {conversationId && <StatusBadge value="Active" />}
          </div>

          <div className="flex-1 p-5 space-y-4 overflow-y-auto bg-[#fbfdff]">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center py-12 px-4">
                <div className="w-14 h-14 rounded-2xl bg-[#eef5ff] flex items-center justify-center mb-4">
                  <Mic className="w-7 h-7 text-[#2563eb]" />
                </div>
                <h4 className="text-base font-semibold text-[#0f2942]">
                  Ready for Mrs. Patil Hindi Rescheduling Demo
                </h4>
                <p className="text-sm text-slate-500 max-w-md mt-1.5">
                  Select <strong>Mrs. Patil</strong>, choose <strong>Hindi</strong>, and click{' '}
                  <strong>Start Conversation</strong>. Speak into your mic or use the text fallback below.
                </p>
              </div>
            ) : (
              messages.map((m, idx) => {
                const isPatient = m.role === 'patient';
                return (
                  <div key={idx} className={`flex ${isPatient ? 'justify-end' : 'justify-start'}`}>
                    <div
                      className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm shadow-xs ${
                        isPatient
                          ? 'bg-[#2563eb] text-white rounded-br-sm'
                          : 'bg-[#eef5ff] text-[#0f2942] border border-blue-100 rounded-bl-sm'
                      }`}
                    >
                      <div className={`flex items-center justify-between gap-3 text-[11px] mb-1 ${isPatient ? 'text-blue-100' : 'text-blue-700 font-semibold'}`}>
                        <span>{isPatient ? selectedPatient?.full_name || 'Patient' : m.agent || 'CareNavigator AI'}</span>
                        <span className="opacity-75">{m.timestamp}</span>
                      </div>
                      <p className="leading-relaxed">{m.text}</p>
                      {m.action_taken && !isPatient && (
                        <div className="mt-2 pt-2 border-t border-blue-200/70 flex items-center gap-1.5 text-[11px] text-emerald-700 font-medium">
                          <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                          <span>{m.action_taken}</span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}
            {sending && (
              <div className="flex justify-start">
                <div className="px-4 py-3 rounded-2xl bg-[#eef5ff] border border-blue-100 text-xs text-blue-700">
                  Processing with {activeAgent}...
                </div>
              </div>
            )}
            {apiError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{apiError}</span>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Suggested Replies */}
          {suggestedReplies.length > 0 && conversationId && (
            <div className="px-4 py-2.5 border-t border-blue-50 bg-[#f8fbff] flex flex-wrap gap-2">
              {suggestedReplies.map((chip) => (
                <button
                  key={chip}
                  disabled={sending}
                  onClick={() => sendMessage(chip)}
                  className="px-3 py-1.5 rounded-full text-xs font-medium bg-white border border-blue-200 text-blue-700 hover:bg-[#eef5ff] transition disabled:opacity-50"
                >
                  {chip}
                </button>
              ))}
            </div>
          )}

          {/* Text Input Fallback */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(textInput);
            }}
            className="p-3.5 border-t border-blue-100 bg-white flex gap-2"
          >
            <input
              type="text"
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              disabled={!conversationId || sending}
              placeholder={
                conversationId
                  ? language === 'Hindi'
                    ? 'Type fallback message (e.g., Monday ko nahi aa sakti. Tuesday ko kar do.)'
                    : 'Type fallback message (e.g., I cannot come Monday. Move to Tuesday.)'
                  : 'Start a conversation to enable voice & text input...'
              }
              className="flex-1 px-4 py-2.5 rounded-xl border border-blue-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30 disabled:bg-slate-50"
            />
            <button
              type="submit"
              disabled={!conversationId || sending || !textInput.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 transition disabled:opacity-45"
            >
              <Send className="w-4 h-4" />
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};

