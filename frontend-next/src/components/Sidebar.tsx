import React from 'react';
import {
  Activity,
  BellRing,
  BookOpenCheck,
  CalendarDays,
  History,
  LayoutDashboard,
  Mic,
  PhoneCall,
  Settings,
  Stethoscope,
  Users,
  X,
} from 'lucide-react';
import type { PageId } from '../types';

interface SidebarProps {
  activePage: PageId;
  onSelect: (page: PageId) => void;
  openTicketCount: number;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: { id: PageId; label: string; icon: React.FC<{ className?: string }> }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'patients', label: 'Patients', icon: Users },
  { id: 'appointments', label: 'Appointments', icon: CalendarDays },
  { id: 'assistant', label: 'AI Voice Assistant', icon: Mic },
  { id: 'calls', label: 'Call Management', icon: PhoneCall },
  { id: 'reminders', label: 'Smart Reminders', icon: BellRing },
  { id: 'services', label: 'Services & Guides', icon: BookOpenCheck },
  { id: 'nurse', label: 'Nurse Dashboard', icon: Stethoscope },
  { id: 'conversations', label: 'Conversation History', icon: History },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activePage,
  onSelect,
  openTicketCount,
  mobileOpen,
  onCloseMobile,
}) => {
  const content = (
    <div className="flex flex-col h-full bg-white border-r border-blue-100 w-64 shrink-0">
      <div className="flex items-center justify-between px-5 py-5 border-b border-blue-50">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#2563eb] to-[#0f2942] flex items-center justify-center shadow-sm">
            <Activity className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-bold text-[#0f2942] leading-tight">CareNavigator</h1>
            <p className="text-[11px] font-medium text-blue-600">Smarter Follow-ups. Better Care.</p>
          </div>
        </div>
        <button
          onClick={onCloseMobile}
          className="lg:hidden p-1 rounded-lg text-slate-400 hover:bg-blue-50"
          aria-label="Close sidebar"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onSelect(item.id);
                onCloseMobile();
              }}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                active
                  ? 'bg-[#2563eb] text-white shadow-sm'
                  : 'text-[#1e3a5f] hover:bg-[#eef5ff]'
              }`}
            >
              <span className="flex items-center gap-3">
                <Icon className={`w-4 h-4 ${active ? 'text-white' : 'text-blue-600'}`} />
                {item.label}
              </span>
              {item.id === 'nurse' && openTicketCount > 0 && (
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                    active ? 'bg-white/25 text-white' : 'bg-blue-100 text-blue-800'
                  }`}
                >
                  {openTicketCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="p-4 m-3 rounded-xl bg-[#eef5ff] border border-blue-100">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-blue-700">
          Fictional Demo Data
        </p>
        <p className="mt-1 text-[11px] text-[#1e3a5f] leading-relaxed">
          Administrative healthcare follow-up demo only. Not for medical diagnosis.
        </p>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:flex h-screen sticky top-0">{content}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-[#0f2942]/30" onClick={onCloseMobile} />
          <div className="relative z-10 h-full">{content}</div>
        </div>
      )}
    </>
  );
};

