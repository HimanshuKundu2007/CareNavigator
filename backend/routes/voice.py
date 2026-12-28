"""
LiveKit Browser Voice Token endpoint.
When LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET are configured (and livekit-api is installed),
issues a real signed room token for WebRTC voice conversations.
Otherwise honestly returns configured=false so the frontend uses the Browser Web Speech API seamlessly.
"""

from fastapi import APIRouter
from pydantic import BaseModel
from config import get_livekit_api_key, get_livekit_api_secret, get_livekit_url, is_livekit_configured

router = APIRouter(prefix="/api/voice", tags=["LiveKit Voice AI"])


class TokenRequest(BaseModel):
    patient_id: int
    language: str = "Hindi"


@router.get("/status")
def voice_status():
    return {
        "livekit_configured": is_livekit_configured(),
        "livekit_url": get_livekit_url() or None,
        "browser_fallback": "Web Speech API + SpeechSynthesis API",
        "speech_pipeline": "Gemini + Whisper (optional) + AI4Bharat Indic TTS (optional)",
    }


@router.post("/token")
def create_livekit_token(payload: TokenRequest):
    if not is_livekit_configured():
        return {
            "configured": False,
            "mode": "browser_web_speech",
            "message": "LiveKit credentials are not configured in backend/.env. Using Browser Web Speech API fallback.",
        }
    try:
        from livekit import api as lk_api  # type: ignore

        room_name = f"carenav-patient-{payload.patient_id}"
        token = (
            lk_api.AccessToken(get_livekit_api_key(), get_livekit_api_secret())
            .with_identity(f"patient-{payload.patient_id}")
            .with_name(f"Patient {payload.patient_id}")
            .with_grants(lk_api.VideoGrants(room_join=True, room=room_name))
            .to_jwt()
        )
        return {
            "configured": True,
            "mode": "livekit_webrtc",
            "url": get_livekit_url(),
            "room": room_name,
            "token": token,
        }
    except ImportError:
        return {
            "configured": False,
            "mode": "browser_web_speech",
            "message": "livekit-api package not installed. Install backend/requirements-voice.txt to enable LiveKit WebRTC tokens.",
        }

