import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'CareNavigator — Smarter Follow-ups. Better Care.',
  description: 'AI-Powered Healthcare Appointment Follow-up System (LangGraph, Gemini, Supabase, Whisper STT, Web Speech TTS).',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-[#f5f9ff] text-[#0f2942] antialiased">{children}</body>
    </html>
  );
}
