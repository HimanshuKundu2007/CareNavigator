import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

if os.getenv("CARENAV_DISABLE_DOTENV", "").strip() != "1":
    load_dotenv(ENV_PATH)


def reload_env() -> None:
    if os.getenv("CARENAV_DISABLE_DOTENV", "").strip() == "1":
        return
    load_dotenv(ENV_PATH, override=True)


def allow_postgres_demo_reset() -> bool:
    return os.getenv("ALLOW_POSTGRES_DEMO_RESET", "").strip().lower() in ("1", "true", "yes")


# --- AI / Gemini ---
def get_gemini_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"


# --- Database (Supabase PostgreSQL) ---
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'carenavigator.db').as_posix()}",
)


def get_supabase_url() -> str:
    return os.getenv("SUPABASE_URL", "").strip()


def get_supabase_configured() -> bool:
    return bool(get_supabase_url() and os.getenv("SUPABASE_ANON_KEY", "").strip())


def is_postgres() -> bool:
    return DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://")


# --- Security / Auth / Webhooks ---
def get_jwt_secret() -> str:
    return os.getenv("JWT_SECRET", "dev-only-change-in-production-carenavigator").strip()


def get_webhook_secret() -> str:
    return os.getenv("TELEPHONY_WEBHOOK_SECRET", "").strip()


# --- Telephony (Plivo + Pipecat + Sarvam — Step 10) ---
def get_sip_provider() -> str:
    return os.getenv("SIP_PROVIDER", "none").strip().lower()


def get_indian_caller_id() -> str:
    return os.getenv("TELEPHONY_CALLER_ID", "").strip()


def is_telephony_configured() -> bool:
    provider = get_sip_provider()
    if provider == "plivo":
        return bool(os.getenv("PLIVO_AUTH_ID", "").strip() and os.getenv("PLIVO_AUTH_TOKEN", "").strip() and get_indian_caller_id())
    if provider == "exotel":
        return bool(
            os.getenv("EXOTEL_API_KEY", "").strip()
            and os.getenv("EXOTEL_API_TOKEN", "").strip()
            and os.getenv("EXOTEL_SID", "").strip()
            and get_indian_caller_id()
        )
    return False


# --- CORS ---
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

# Fixed safety messages — NEVER rewritten by Gemini
SAFETY_MESSAGE_EN = (
    "Important Notice: CareNavigator is an administrative appointment assistant and cannot provide "
    "medical diagnosis, medication advice, or emergency care. If you are experiencing a medical emergency "
    "or concerning symptoms, please call 108 (Ambulance) or 112 (Emergency) immediately, or visit the "
    "nearest hospital emergency department. I have created a priority escalation ticket for our staff."
)

SAFETY_MESSAGE_HI = (
    "Mahatvapurna Soochna: CareNavigator sirf administrative appointment assistance ke liye hai aur "
    "medical diagnosis ya dawai ki salah nahi de sakta. Agar aapko koi lakshan (symptoms) ya emergency hai, "
    "to kripya turant 108 (Ambulance) ya 112 (Emergency) par call karein ya nazdeeki hospital emergency "
    "jaayein. Maine hamari staff team ke liye priority escalation ticket bana diya hai."
)
