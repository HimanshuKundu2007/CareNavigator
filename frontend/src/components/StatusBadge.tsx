import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  Confirmed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Rescheduled: 'bg-blue-50 text-blue-700 border-blue-200',
  Completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Granted: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Sent: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Pending: 'bg-amber-50 text-amber-700 border-amber-200',
  Prepared: 'bg-sky-50 text-sky-700 border-sky-200',
  'Reschedule Requested': 'bg-indigo-50 text-indigo-700 border-indigo-200',
  'Verification Pending': 'bg-purple-50 text-purple-700 border-purple-200',
  'In Progress': 'bg-blue-50 text-blue-700 border-blue-200',
  Active: 'bg-blue-50 text-blue-700 border-blue-200',
  Open: 'bg-amber-50 text-amber-700 border-amber-200',
  Escalated: 'bg-rose-50 text-rose-700 border-rose-200',
  Cancelled: 'bg-rose-50 text-rose-700 border-rose-200',
  Declined: 'bg-rose-50 text-rose-700 border-rose-200',
  Urgent: 'bg-rose-100 text-rose-800 border-rose-300',
  High: 'bg-orange-50 text-orange-700 border-orange-200',
  Medium: 'bg-sky-50 text-sky-700 border-sky-200',
  Low: 'bg-slate-50 text-slate-600 border-slate-200',
  'Not Sent': 'bg-slate-50 text-slate-500 border-slate-200',
};

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const cls = STATUS_STYLES[value] || 'bg-slate-50 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {value}
    </span>
  );
};

