'use client';

import React, { useState } from 'react';
import { LogIn, ShieldCheck } from 'lucide-react';
import { api, setAuthToken } from '../services/api';
import type { StaffUser } from '../types';
import { Modal } from './Modal';

interface StaffAuthModalProps {
  open: boolean;
  onClose: () => void;
  onLoggedIn: (user: StaffUser) => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

const DEMO_ACCOUNTS = [
  { label: 'Nurse', email: 'nurse@carenav.demo', pwd: 'nurse123', badge: 'bg-blue-50 text-blue-700 border-blue-200' },
  { label: 'Supervisor', email: 'supervisor@carenav.demo', pwd: 'super123', badge: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  { label: 'Admin', email: 'admin@carenav.demo', pwd: 'admin123', badge: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
];

export const StaffAuthModal: React.FC<StaffAuthModalProps> = ({
  open,
  onClose,
  onLoggedIn,
  onNotify,
}) => {
  const [email, setEmail] = useState('admin@carenav.demo');
  const [password, setPassword] = useState('admin123');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.loginStaff(email, password);
      setAuthToken(res.access_token);
      onLoggedIn(res.user);
      onNotify(`Signed in as ${res.user.full_name} (${res.user.role}).`);
      onClose();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Login failed', 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal open={open} title="Staff Sign In (JWT RBAC)" onClose={onClose} maxWidth="max-w-md">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="p-3 rounded-xl bg-[#eef5ff] border border-blue-100 text-xs text-[#1e3a5f] flex items-start gap-2">
          <ShieldCheck className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
          <span>Role-based access controls approved instruction publishing and admin demo resets.</span>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {DEMO_ACCOUNTS.map((acc) => (
            <button
              key={acc.label}
              type="button"
              onClick={() => {
                setEmail(acc.email);
                setPassword(acc.pwd);
              }}
              className={`px-2.5 py-1 rounded-full text-[11px] font-semibold border transition hover:opacity-85 ${acc.badge}`}
            >
              Fill {acc.label}
            </button>
          ))}
        </div>

        <div>
          <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Staff Email</label>
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-[#1e3a5f] mb-1">Password</label>
          <input
            required
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full px-3.5 py-2 rounded-xl border border-blue-200 text-sm"
          />
        </div>
        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={onClose} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">
            Cancel
          </button>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            <LogIn className="w-4 h-4" />
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </div>
      </form>
    </Modal>
  );
};
