from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import CORS_ORIGINS
from database import Base, SessionLocal, engine
from seed import seed_database
from services.scheduler_service import start_scheduler, stop_scheduler
from routes import (
    appointments,
    assistant,
    calls,
    conversations,
    dashboard,
    patients,
    reminders,
    settings,
    tickets,
    voice,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="CareNavigator API",
    description="AI-Powered Healthcare Assistant — LangGraph, Gemini, LiveKit SIP, APScheduler, Supabase-ready.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(assistant.router)
app.include_router(calls.router)
app.include_router(reminders.router)
app.include_router(voice.router)
app.include_router(tickets.router)
app.include_router(conversations.router)
app.include_router(settings.router)


@app.get("/")
def root():
    return {
        "name": "CareNavigator API",
        "version": "2.0.0",
        "tagline": "Smarter Follow-ups. Better Care.",
        "status": "running",
        "docs": "/docs",
        "demo_notice": "All records are fictional demonstration data. Administrative assistance only.",
    }
