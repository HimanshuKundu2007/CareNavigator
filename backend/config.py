import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


def reload_env() -> None:
    load_dotenv(ENV_PATH, override=True)


# --- AI / Gemini ---
def get_gemini_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"


# --- Database (Supabase PostgreSQL preferred, SQLite fallback for local dev) ---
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


# --- LiveKit Voice AI ---
def get_livekit_url() -> str:
    return os.getenv("LIVEKIT_URL", "").strip()


def get_livekit_api_key() -> str:
    return os.getenv("LIVEKIT_API_KEY", "").strip()


def get_livekit_api_secret() -> str:
    return os.getenv("LIVEKIT_API_SECRET", "").strip()


def is_livekit_configured() -> bool:
    return bool(get_livekit_url() and get_livekit_api_key() and get_livekit_api_secret())


# --- Indian SIP / Telephony (Plivo / Exotel / LiveKit SIP) ---
def get_sip_provider() -> str:
    return os.getenv("SIP_PROVIDER", "none").strip().lower()


def get_sip_trunk_id() -> str:
    return os.getenv("LIVEKIT_SIP_TRUNK_ID", "").strip()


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
    if provider == "livekit_sip":
        return bool(is_livekit_configured() and get_sip_trunk_id() and get_indian_caller_id())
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

SAFETY_MESSAGE_EN = (
    "Important Notice: CareNavigator is an administrative appointment assistant and cannot provide "
    "medical diagnosis, medication advice, or emergency care. If you are experiencing a medical emergency, "
    "please call 112 / 108 or visit the nearest hospital emergency department immediately. "
    "I have created a priority escalation for our nursing team to contact you."
)

SAFETY_MESSAGE_HI = (
    "Mahatvapurna Soochna: CareNavigator sirf administrative appointment assistance ke liye hai aur "
    "medical diagnosis ya dawai ki salah nahi de sakta. Agar aapki tabiyat gambhir hai ya emergency hai, "
    "to kripya turant 112 / 108 ya nazdeeki hospital emergency par sampark karein. "
    "Maine hamari nursing team ke liye priority escalation bana diya hai."
)
