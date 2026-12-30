from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from config import CORS_ORIGINS
from database import Base, SessionLocal, engine
from seed import seed_database
from services.scheduler_service import start_scheduler, stop_scheduler
from routes import (
    appointments,
    assistant,
    auth,
    calls,
    conversations,
    dashboard,
    patients,
    reminders,
    services,
    settings,
    speech,
    tickets,
    traces,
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
    description="AI-Powered Healthcare Assistant — LangGraph, Gemini, Whisper STT, Web Speech TTS, APScheduler, Supabase.",
    version="2.1.0",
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
app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(assistant.router)
app.include_router(calls.router)
app.include_router(reminders.router)
app.include_router(services.router)
app.include_router(speech.router)
app.include_router(tickets.router)
app.include_router(traces.router)
app.include_router(conversations.router)
app.include_router(settings.router)


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


@app.get("/api/health")
def health():
    return {
        "name": "CareNavigator API",
        "version": "2.0.0",
        "tagline": "Smarter Follow-ups. Better Care.",
        "status": "running",
        "docs": "/docs",
        "demo_notice": "All records are fictional demonstration data. Administrative assistance only.",
    }


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/")
    def serve_frontend_root():
        return FileResponse(str(FRONTEND_DIST / "index.html"))

    @app.get("/{full_path:path}")
    def serve_frontend_spa(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            return {"detail": "Not found"}
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
else:
    @app.get("/")
    def root():
        return health()
