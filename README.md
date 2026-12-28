# CareNavigator — Smarter Follow-ups. Better Care.

A complete, working hackathon demonstration of an **AI-Powered Healthcare Appointment Follow-up System**.

> **Disclaimer:** All patient records are **fictional demonstration data**. CareNavigator is strictly an **administrative healthcare appointment assistant** — it does **not** provide medical diagnosis, prescribe medication, or recommend treatments.

## Features

- **Overview Dashboard**: Live metrics from SQLite (total patients, upcoming/confirmed/pending/rescheduling appointments, open care tickets), appointment status chart, pending nurse follow-ups, and recent audit activity.
- **Patient Management**: Add, edit, delete (with confirmation), search, and inspect full patient appointment & conversation history.
- **Appointment Management**: Book from live available slots only, confirm, cancel (releases slot), reschedule (requires confirmation, atomic DB update + verification), duplicate prevention, and **Simulate Cancelled Doctor Session** (auto-flags appointments and creates follow-up tickets).
- **AI Voice Assistant (Main Feature)**: Real Browser Web Speech API (`hi-IN` / `en-IN`) speech recognition, real Web Audio API waveform while listening, SpeechSynthesis voice output, Hindi/English/Hinglish support, patient selector, text-input fallback, and quick-reply chips.
- **Modular AI Agent Architecture**:
  - `Intake Agent` (intent detection + deterministic safety/emergency check)
  - `Appointment Agent` (availability checks, slot offers, confirmation-gated rescheduling, DB verification)
  - `Reminder Agent` (prepares & logs reminders)
  - `Verification Agent` (never auto-completes visits; creates Nurse Verification tickets)
  - `Human Escalation Agent` (creates deduplicated Care Tickets & Urgent Safety Alerts)
- **Nurse Dashboard**: Filter tickets, assign staff, edit priority/deadlines, add notes, and manually mark tickets Resolved.
- **Conversation History & Audit Log**: Full saved transcripts and every important database change.
- **Settings**: Gemini API configuration status (never exposes key to frontend) and one-click **Reset Demo Database**.

## Tech Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Lucide React
- **Backend**: Python, FastAPI, REST APIs, SQLAlchemy ORM, SQLite
- **AI**: Google Gemini API (`google-genai` SDK) with transparent local state-based workflow fallback when no API key is configured
- **Voice**: Browser Web Speech API + SpeechSynthesis API + Web Audio AnalyserNode

## Quick Start (Windows)

Double-click **`start.bat`** in the project root! It opens two terminals:
- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Interactive API Docs: `http://localhost:8000/docs`

### Manual Start

**Backend:**
```powershell
cd backend
py -m venv venv
.\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

**Frontend:**
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

## Enabling Google Gemini API

1. Copy `backend/.env.example` to `backend/.env`.
2. Add your API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```
3. Restart the backend server. The AI Voice Assistant badge switches from **Demo Workflow Engine** to **Gemini API Live**.

## Demo Scenario (Mrs. Patil — Hindi Voice Rescheduling)

1. Open **AI Voice Assistant** (`http://localhost:5173`).
2. Select **Mrs. Patil** and **Hindi**.
3. Click **Start Conversation** — AI greets in Hindi/Hinglish.
4. Say or type: `Haan`
5. Say or type: `Monday ko nahi aa sakti. Tuesday ko kar do.`
6. AI checks live SQLite availability and offers **Tuesday at 11:00 AM**.
7. Say or type: `Haan`
8. Backend atomically releases Monday 10:00 AM, reserves Tuesday 11:00 AM, verifies DB update, logs the audit entry, and confirms.

## Running Automated Workflow Tests

With the backend venv installed:
```powershell
cd backend
.\venv\Scripts\python.exe tests\test_workflows.py
```
Covers all 5 required tests plus the safety emergency alert check.

