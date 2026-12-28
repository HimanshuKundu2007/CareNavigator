import React from 'react';
import { X } from 'lucide-react';

interface ModalProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  maxWidth?: string;
}

export const Modal: React.FC<ModalProps> = ({
  open,
  title,
  onClose,
  children,
  maxWidth = 'max-w-lg',
}) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0f2942]/35 backdrop-blur-xs">
      <div className={`w-full ${maxWidth} bg-white rounded-2xl shadow-xl border border-blue-100 overflow-hidden`}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-blue-50 bg-[#f8fbff]">
          <h3 className="text-base font-semibold text-[#0f2942]">{title}</h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-500 hover:bg-blue-100/60 hover:text-[#0f2942] transition"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-6 max-h-[80vh] overflow-y-auto">{children}</div>
      </div>
    </div>
  );
};

