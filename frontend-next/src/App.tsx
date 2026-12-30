'use client';

import React, { useEffect, useState } from 'react';
import { CheckCircle2, LogIn, LogOut, Menu, ShieldCheck, XCircle } from 'lucide-react';
import { Sidebar } from './components/Sidebar';
import { CareBot } from './components/CareBot';
import { StaffAuthModal } from './components/StaffAuthModal';
import { Overview } from './views/Overview';
import { Patients } from './views/Patients';
import { Appointments } from './views/Appointments';
import { VoiceAssistant } from './views/VoiceAssistant';
import { CallManagement } from './views/CallManagement';
import { Reminders } from './views/Reminders';
import { Services } from './views/Services';
import { NurseDashboard } from './views/NurseDashboard';
import { ConversationHistory } from './views/ConversationHistory';
import { Settings } from './views/Settings';
import { api, getAuthToken, setAuthToken } from './services/api';
import type { PageId, StaffUser } from './types';

interface ToastState {
  msg: string;
  type: 'success' | 'error';
}

export function App() {
  const [page, setPage] = useState<PageId>('overview');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);
  const [openTicketCount, setOpenTicketCount] = useState(0);
  const [toast, setToast] = useState<ToastState | null>(null);
  const [staffUser, setStaffUser] = useState<StaffUser | null>(null);
  const [loginOpen, setLoginOpen] = useState(false);

  const notify = (msg: string, type: 'success' | 'error' = 'success') => {
    setToast({ msg, type });
    window.setTimeout(() => setToast(null), 4000);
  };

  const bumpRefresh = () => setRefreshTick((t) => t + 1);

  useEffect(() => {
    api
      .getDashboard()
      .then((d) => setOpenTicketCount(d.metrics.open_care_tickets))
      .catch(() => {});
  }, [refreshTick]);

  // Restore staff session if a valid token exists in localStorage
  useEffect(() => {
    if (!getAuthToken()) return;
    api
      .getMe()
      .then((u) => setStaffUser(u))
      .catch(() => setAuthToken(null));
  }, []);

  const handleLogout = () => {
    setAuthToken(null);
    setStaffUser(null);
    notify('Signed out of staff session.');
  };

  const pageLabel =
    page === 'assistant'
      ? 'AI Voice Assistant'
      : page === 'nurse'
      ? 'Nurse Dashboard'
      : page === 'services'
      ? 'Services & Guides'
      : page;

  return (
    <div className="min-h-screen flex bg-[#f5f9ff] text-[#0f2942]">
      <Sidebar
        activePage={page}
        onSelect={setPage}
        openTicketCount={openTicketCount}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white/90 backdrop-blur-sm border-b border-blue-100 px-4 lg:px-8 py-3 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-[#0f2942] hover:bg-[#eef5ff]"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="text-xs font-medium text-slate-500">
              CareNavigator <span className="mx-1.5 text-blue-300">/</span>{' '}
              <span className="text-[#0f2942] font-semibold capitalize">{pageLabel}</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden md:flex items-center gap-2 text-xs text-blue-700 bg-[#eef5ff] border border-blue-100 px-3 py-1 rounded-full font-medium">
              Administrative Follow-up Demo • Fictional Data
            </div>

            {staffUser ? (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">{staffUser.full_name}</span>
                  <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-emerald-200/70">
                    {staffUser.role}
                  </span>
                </span>
                <button
                  onClick={handleLogout}
                  className="p-1.5 rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-600 transition"
                  title="Sign out"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => setLoginOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-blue-200 text-xs font-semibold text-[#1e3a5f] hover:bg-[#eef5ff] transition"
              >
                <LogIn className="w-3.5 h-3.5 text-blue-600" />
                Staff Sign In
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto">
          {page === 'overview' && <Overview onNavigate={setPage} refreshTick={refreshTick} />}
          {page === 'patients' && <Patients onDataChanged={bumpRefresh} onNotify={notify} />}
          {page === 'appointments' && <Appointments onDataChanged={bumpRefresh} onNotify={notify} />}
          {page === 'assistant' && <VoiceAssistant onDataChanged={bumpRefresh} onNotify={notify} />}
          {page === 'calls' && <CallManagement onDataChanged={bumpRefresh} onNotify={notify} />}
          {page === 'reminders' && <Reminders onDataChanged={bumpRefresh} onNotify={notify} />}
          {page === 'services' && (
            <Services staffUser={staffUser} onRequestLogin={() => setLoginOpen(true)} onNotify={notify} />
          )}
          {page === 'nurse' && <NurseDashboard onDataChanged={bumpRefresh} onNotify={notify} refreshTick={refreshTick} />}
          {page === 'conversations' && <ConversationHistory onNotify={notify} refreshTick={refreshTick} />}
          {page === 'settings' && (
            <Settings
              staffUser={staffUser}
              onRequestLogin={() => setLoginOpen(true)}
              onDataChanged={bumpRefresh}
              onNotify={notify}
            />
          )}
        </main>
      </div>

      <StaffAuthModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        onLoggedIn={setStaffUser}
        onNotify={notify}
      />

      {/* Floating CareBot Guide */}
      <CareBot activePage={page} onNavigate={setPage} openTicketCount={openTicketCount} />

      {/* Toast */}
      {toast && (
        <div className="fixed bottom-5 left-5 z-50 max-w-md">
          <div
            className={`flex items-center gap-2.5 px-4 py-3 rounded-xl shadow-lg border text-sm font-medium ${
              toast.type === 'error'
                ? 'bg-rose-600 text-white border-rose-700'
                : 'bg-[#0f2942] text-white border-blue-900'
            }`}
          >
            {toast.type === 'error' ? (
              <XCircle className="w-4 h-4 shrink-0" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            )}
            <span>{toast.msg}</span>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
