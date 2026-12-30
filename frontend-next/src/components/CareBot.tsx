'use client';

import React, { useEffect, useState } from 'react';
import { CalendarDays, Mic, Minimize2, Sparkles, Stethoscope, X } from 'lucide-react';
import type { PageId } from '../types';

interface CareBotProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  openTicketCount: number;
}

const PAGE_TIPS: Record<PageId, { title: string; tip: string; badge: string }> = {
  overview: {
    title: 'Welcome to CareNavigator!',
    tip: 'Your live metrics come straight from the connected database. Click the blue button anytime to jump into the AI Voice Assistant.',
    badge: 'Guide Active',
  },
  patients: {
    title: 'Managing Patients',
    tip: 'Search, add, edit, or view a patient’s full appointment and conversation history. All seeded records are fictional demo data.',
    badge: 'Patients Helper',
  },
  appointments: {
    title: 'Smart Scheduling',
    tip: 'Only open slots can be booked, and rescheduling always asks for confirmation first. Try "Simulate Cancelled Session" to test per-patient rebooking!',
    badge: 'Slot Guard On',
  },
  assistant: {
    title: 'Hindi / English Voice Demo',
    tip: 'Select Mrs. Patil (Hindi) and say or type: "Monday ko nahi aa sakti. Tuesday ko kar do." — I check live slots and confirm before updating.',
    badge: 'Ready to Talk',
  },
  calls: {
    title: 'Consented Calling Only',
    tip: 'Outbound calls check patient consent & opt-out status first. Without Plivo/Exotel keys, calls honestly report unconfigured.',
    badge: 'Compliance Guard',
  },
  reminders: {
    title: 'APScheduler Reminders',
    tip: 'Click "Process Due Now" to trigger scheduled in-app reminders. SMS/voice reminders stay pending until a real provider confirms delivery.',
    badge: 'Scheduler Active',
  },
  services: {
    title: 'Approved Guides Only',
    tip: 'Every hospital instruction here comes from the database with its source policy and review date. Sign in as Supervisor/Admin to publish new ones.',
    badge: 'Verified Info',
  },
  nurse: {
    title: 'Nurse Escalation Queue',
    tip: 'Real deadlines escalate overdue tickets to the supervisor automatically — unresolved cases are never auto-closed.',
    badge: 'Safety Active',
  },
  conversations: {
    title: 'Transcripts & Audit Trail',
    tip: 'Review full multi-turn conversations saved in the database plus every action logged across the workflow.',
    badge: 'Audit Verified',
  },
  settings: {
    title: 'System Status',
    tip: 'Check live Gemini, LangGraph, Supabase, APScheduler, and telephony configuration status. Reset demo data is admin-only.',
    badge: 'System Check',
  },
};

export const CareBot: React.FC<CareBotProps> = ({ activePage, onNavigate, openTicketCount }) => {
  const [open, setOpen] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [scrollOffset, setScrollOffset] = useState(0);
  const [look, setLook] = useState({ x: 0, y: 0 });
  const [blinking, setBlinking] = useState(false);

  // Subtle parallax drift on scroll so CareBot moves gently with the page
  useEffect(() => {
    const onScroll = () => {
      const y = window.scrollY || 0;
      setScrollOffset(Math.min(18, Math.round(y * 0.04)));
    };
    const onMouseMove = (e: MouseEvent) => {
      const dx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 4;
      const dy = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * 3;
      setLook({ x: dx, y: dy });
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('mousemove', onMouseMove, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('mousemove', onMouseMove);
    };
  }, []);

  // Gentle natural eye blink every few seconds
  useEffect(() => {
    const id = window.setInterval(() => {
      setBlinking(true);
      window.setTimeout(() => setBlinking(false), 180);
    }, 4200);
    return () => window.clearInterval(id);
  }, []);

  const info = PAGE_TIPS[activePage] || PAGE_TIPS.overview;

  if (hidden) {
    return (
      <button
        onClick={() => setHidden(false)}
        className="fixed bottom-5 right-5 z-40 inline-flex items-center gap-2 px-3.5 py-2 rounded-full bg-white border border-blue-200 shadow-lg text-xs font-semibold text-[#0f2942] hover:bg-[#eef5ff] transition"
        title="Show CareBot Assistant"
      >
        <Sparkles className="w-3.5 h-3.5 text-blue-600" />
        CareBot
      </button>
    );
  }

  return (
    <div
      className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3 pointer-events-none"
      style={{ transform: `translateY(-${scrollOffset}px)`, transition: 'transform 220ms ease-out' }}
    >
      {/* Interactive Help Card */}
      {open && (
        <div className="pointer-events-auto w-72 sm:w-80 rounded-2xl bg-white/95 backdrop-blur-md border border-blue-200 shadow-2xl overflow-hidden animate-[carebot-pop_180ms_ease-out]">
          <div className="px-4 py-3 bg-gradient-to-r from-[#0f2942] to-[#2563eb] text-white flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-sky-300" />
              <div>
                <p className="text-xs font-bold leading-tight">CareBot Guide</p>
                <p className="text-[10px] text-sky-200">{info.badge}</p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={() => setHidden(true)}
                className="p-1 rounded-lg hover:bg-white/15 transition"
                title="Minimize CareBot"
              >
                <Minimize2 className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setOpen(false)}
                className="p-1 rounded-lg hover:bg-white/15 transition"
                title="Close help card"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div className="p-4 space-y-3">
            <div>
              <h4 className="text-sm font-semibold text-[#0f2942]">{info.title}</h4>
              <p className="text-xs text-[#1e3a5f] mt-1 leading-relaxed">{info.tip}</p>
            </div>

            {openTicketCount > 0 && activePage !== 'nurse' && (
              <button
                onClick={() => {
                  onNavigate('nurse');
                  setOpen(false);
                }}
                className="w-full text-left px-3 py-2 rounded-xl bg-amber-50 border border-amber-200 text-[11px] font-medium text-amber-800 hover:bg-amber-100 transition"
              >
                {openTicketCount} open nurse escalation ticket{openTicketCount > 1 ? 's' : ''} — click to review →
              </button>
            )}

            <div className="grid grid-cols-3 gap-1.5 pt-1">
              <button
                onClick={() => {
                  onNavigate('assistant');
                  setOpen(false);
                }}
                className="flex flex-col items-center gap-1 p-2 rounded-xl bg-[#eef5ff] border border-blue-100 text-[10px] font-semibold text-[#0f2942] hover:bg-blue-100 transition"
              >
                <Mic className="w-3.5 h-3.5 text-blue-600" />
                Voice AI
              </button>
              <button
                onClick={() => {
                  onNavigate('appointments');
                  setOpen(false);
                }}
                className="flex flex-col items-center gap-1 p-2 rounded-xl bg-[#eef5ff] border border-blue-100 text-[10px] font-semibold text-[#0f2942] hover:bg-blue-100 transition"
              >
                <CalendarDays className="w-3.5 h-3.5 text-blue-600" />
                Slots
              </button>
              <button
                onClick={() => {
                  onNavigate('nurse');
                  setOpen(false);
                }}
                className="flex flex-col items-center gap-1 p-2 rounded-xl bg-[#eef5ff] border border-blue-100 text-[10px] font-semibold text-[#0f2942] hover:bg-blue-100 transition"
              >
                <Stethoscope className="w-3.5 h-3.5 text-blue-600" />
                Nurse
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Floating Robot Trigger */}
      <button
        onClick={() => setOpen((v) => !v)}
        className="pointer-events-auto group relative flex items-center justify-center w-20 h-20 focus:outline-none"
        aria-label="Toggle CareBot helper"
        title="Click CareBot for tips & quick navigation"
      >
        {/* Glowing blue halo */}
        <span className="absolute inset-2 rounded-full bg-blue-400/25 blur-xl group-hover:bg-blue-500/40 transition-all duration-300" />

        {/* Status dot indicator */}
        {openTicketCount > 0 && !open && (
          <span className="absolute top-1.5 right-1.5 z-20 flex items-center justify-center min-w-[20px] h-5 px-1 rounded-full bg-blue-600 text-white text-[10px] font-bold shadow-md border-2 border-white">
            {openTicketCount}
          </span>
        )}

        {/* Small floating prompt pill on hover */}
        {!open && (
          <span className="absolute right-[78px] whitespace-nowrap px-2.5 py-1 rounded-full bg-[#0f2942] text-white text-[11px] font-medium shadow-md opacity-0 group-hover:opacity-100 translate-x-1 group-hover:translate-x-0 transition-all duration-200 pointer-events-none">
            Need help?
          </span>
        )}

        {/* Animated SVG Robot inspired by glossy white/blue AI assistant */}
        <svg
          viewBox="0 0 120 130"
          className="relative z-10 w-20 h-20 drop-shadow-[0_8px_16px_rgba(37,99,235,0.35)] animate-[carebot-float_3.4s_ease-in-out_infinite]"
        >
          <defs>
            <linearGradient id="cb-body" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#ffffff" />
              <stop offset="65%" stopColor="#e8f1ff" />
              <stop offset="100%" stopColor="#bfd7ff" />
            </linearGradient>
            <linearGradient id="cb-visor" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0b2545" />
              <stop offset="100%" stopColor="#134074" />
            </linearGradient>
            <linearGradient id="cb-glow" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#60a5fa" />
              <stop offset="100%" stopColor="#2563eb" />
            </linearGradient>
          </defs>

          {/* Soft blue ground shadow */}
          <ellipse cx="60" cy="122" rx="22" ry="4" fill="#2563eb" opacity="0.18" />

          {/* Left Arm */}
          <g className="origin-[38px_72px] animate-[carebot-wave_3.6s_ease-in-out_infinite]">
            <path d="M36 74 C24 80, 18 93, 21 101 C24 106, 33 102, 39 90 Z" fill="url(#cb-body)" stroke="#dbeafe" strokeWidth="1.5" />
          </g>

          {/* Right Arm */}
          <path d="M84 74 C96 80, 102 93, 99 101 C96 106, 87 102, 81 90 Z" fill="url(#cb-body)" stroke="#dbeafe" strokeWidth="1.5" />

          {/* Body */}
          <path
            d="M36 68 C36 62, 84 62, 84 68 C86 88, 76 112, 60 112 C44 112, 34 88, 36 68 Z"
            fill="url(#cb-body)"
            stroke="#dbeafe"
            strokeWidth="1.5"
          />
          {/* Subtle chest light */}
          <circle cx="60" cy="88" r="5" fill="url(#cb-glow)" opacity="0.85" />
          <circle cx="60" cy="88" r="2.2" fill="#e0f2fe" />

          {/* Headphone ears */}
          <rect x="19" y="34" width="9" height="19" rx="4.5" fill="#94b8e8" stroke="#ffffff" strokeWidth="1.5" />
          <rect x="92" y="34" width="9" height="19" rx="4.5" fill="#94b8e8" stroke="#ffffff" strokeWidth="1.5" />

          {/* Head */}
          <ellipse cx="60" cy="41" rx="34" ry="26" fill="url(#cb-body)" stroke="#dbeafe" strokeWidth="1.5" />
          {/* Gloss highlight on forehead */}
          <ellipse cx="52" cy="23" rx="14" ry="5" fill="#ffffff" opacity="0.85" />

          {/* Visor screen */}
          <rect x="33" y="31" width="54" height="22" rx="9" fill="url(#cb-visor)" stroke="#60a5fa" strokeWidth="1.5" />

          {/* Happy glowing eyes tracking cursor slightly */}
          <g style={{ transform: `translate(${look.x}px, ${look.y}px)`, transition: 'transform 120ms ease-out' }}>
            {blinking ? (
              <>
                <line x1="43" y1="42" x2="53" y2="42" stroke="#7dd3fc" strokeWidth="3" strokeLinecap="round" />
                <line x1="67" y1="42" x2="77" y2="42" stroke="#7dd3fc" strokeWidth="3" strokeLinecap="round" />
              </>
            ) : (
              <>
                <path d="M42 44 Q48 36 54 44" fill="none" stroke="#7dd3fc" strokeWidth="3.2" strokeLinecap="round" />
                <path d="M66 44 Q72 36 78 44" fill="none" stroke="#7dd3fc" strokeWidth="3.2" strokeLinecap="round" />
              </>
            )}
          </g>
        </svg>
      </button>
    </div>
  );
};
