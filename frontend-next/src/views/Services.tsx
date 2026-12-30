'use client';

import React, { useEffect, useState } from 'react';
import { BookOpenCheck, Calendar, Plus, Search, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { ApprovedInstruction, StaffUser } from '../types';
import { Modal } from '../components/Modal';

interface ServicesProps {
  staffUser: StaffUser | null;
  onRequestLogin: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export const Services: React.FC<ServicesProps> = ({ staffUser, onRequestLogin, onNotify }) => {
  const [items, setItems] = useState<ApprovedInstruction[]>([]);
  const [query, setQuery] = useState('');
  const [lang, setLang] = useState<'English' | 'Hindi'>('English');
  const [notFoundMsg, setNotFoundMsg] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);

  const [form, setForm] = useState({
    topic: '',
    department: '',
    service_name: '',
    content_en: '',
    content_hi: '',
    source: '',
    review_date: new Date().toISOString().slice(0, 10),
  });

  const loadAll = async () => {
    setNotFoundMsg(null);
    try {
      const list = await api.getApprovedInstructions();
      setItems(list);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to load approved instructions', 'error');
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) {
      loadAll();
      return;
    }
    try {
      const res = await api.findService(query, lang);
      if (!res.found) {
        setItems([]);
        setNotFoundMsg(res.message || 'No approved instruction found.');
      } else {
        setNotFoundMsg(null);
        setItems(res.results);
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Search failed', 'error');
    }
  };

  const canPublish = staffUser && (staffUser.role === 'admin' || staffUser.role === 'supervisor');

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createApprovedInstruction(form);
      onNotify(`Approved instruction "${form.topic}" published.`);
      setCreateOpen(false);
      setForm({
        topic: '',
        department: '',
        service_name: '',
        content_en: '',
        content_hi: '',
        source: '',
        review_date: new Date().toISOString().slice(0, 10),
      });
      loadAll();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to publish instruction', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#0f2942]">Services & Approved Instructions</h2>
          <p className="text-sm text-slate-600">
            Database-backed guidance with explicit source and review dates. The AI never invents instructions.
          </p>
        </div>
        {canPublish ? (
          <button
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Add Instruction
          </button>
        ) : (
          <button
            onClick={onRequestLogin}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white border border-blue-200 text-xs font-semibold text-[#1e3a5f] hover:bg-[#eef5ff]"
          >
            <ShieldCheck className="w-4 h-4 text-blue-600" />
            Sign in as Supervisor / Admin to Add
          </button>
        )}
      </div>

      <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              if (!e.target.value.trim()) loadAll();
            }}
            placeholder="Search approved services (e.g., cardiology, diabetes, emergency)..."
            className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-blue-100 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
        <select
          value={lang}
          onChange={(e) => setLang(e.target.value as 'English' | 'Hindi')}
          className="px-3.5 py-2.5 rounded-xl bg-white border border-blue-100 text-sm"
        >
          <option value="English">English</option>
          <option value="Hindi">Hindi</option>
        </select>
        <button
          type="submit"
          className="px-4 py-2.5 rounded-xl bg-[#eef5ff] border border-blue-200 text-sm font-semibold text-[#1e3a5f] hover:bg-blue-100"
        >
          Find Service
        </button>
      </form>

      {notFoundMsg && (
        <div className="p-6 rounded-2xl bg-amber-50 border border-amber-200 text-sm text-amber-900">
          {notFoundMsg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {items.map((item) => (
          <div key={item.id} className="p-5 rounded-2xl bg-white border border-blue-100 shadow-xs flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-blue-600">
                    {item.department}
                  </span>
                  <h3 className="text-base font-bold text-[#0f2942]">{item.service_name}</h3>
                </div>
                <BookOpenCheck className="w-5 h-5 text-blue-500 shrink-0" />
              </div>
              <p className="mt-2.5 text-sm text-[#1e3a5f] leading-relaxed">
                {lang === 'Hindi' ? item.content_hi : item.content_en}
              </p>
            </div>
            <div className="pt-3 border-t border-blue-50 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
              <span><strong>Source:</strong> {item.source}</span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                <Calendar className="w-3 h-3" />
                Reviewed {item.review_date}
              </span>
            </div>
          </div>
        ))}
      </div>

      <Modal open={createOpen} title="Add Approved Hospital Instruction" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <input required placeholder="Topic key (e.g., radiology)" value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} className="px-3 py-2 rounded-xl border border-blue-200 text-sm" />
            <input required placeholder="Department" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="px-3 py-2 rounded-xl border border-blue-200 text-sm" />
          </div>
          <input required placeholder="Service name" value={form.service_name} onChange={(e) => setForm({ ...form, service_name: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm" />
          <textarea required rows={2} placeholder="Approved instruction (English)" value={form.content_en} onChange={(e) => setForm({ ...form, content_en: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm" />
          <textarea required rows={2} placeholder="Approved instruction (Hindi / Hinglish)" value={form.content_hi} onChange={(e) => setForm({ ...form, content_hi: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-blue-200 text-sm" />
          <div className="grid grid-cols-2 gap-3">
            <input required placeholder="Source policy document" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} className="px-3 py-2 rounded-xl border border-blue-200 text-sm" />
            <input required type="date" value={form.review_date} onChange={(e) => setForm({ ...form, review_date: e.target.value })} className="px-3 py-2 rounded-xl border border-blue-200 text-sm" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 rounded-xl border border-blue-200 text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-xl bg-[#2563eb] text-white text-sm font-medium hover:bg-blue-700">Publish</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
