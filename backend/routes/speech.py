"""
Whisper Speech-to-Text endpoint (Step 9) — Hindi + English with honest text fallback.
Supports `faster-whisper` or OpenAI `whisper` when installed locally.
NEVER fakes a transcript if neither package is installed.
"""

import os
import tempfile
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

router = APIRouter(prefix="/api/speech", tags=["Whisper Speech-to-Text"])

try:
    from faster_whisper import WhisperModel  # type: ignore

    _WHISPER_BACKEND = "faster_whisper"
except ImportError:
    try:
        import whisper  # type: ignore

        _WHISPER_BACKEND = "openai_whisper"
    except ImportError:
        _WHISPER_BACKEND = None

_model_cache = None


@router.get("/status")
def whisper_status():
    return {
        "whisper_installed": _WHISPER_BACKEND is not None,
        "backend": _WHISPER_BACKEND,
        "model": os.getenv("WHISPER_MODEL", "small"),
        "tts": "Browser Web Speech API (speechSynthesis)",
        "fallback": "text_input",
        "note": (
            f"Whisper STT ready via {_WHISPER_BACKEND}."
            if _WHISPER_BACKEND
            else "Whisper is not installed in this environment. Frontend falls back honestly to text input (Web Speech TTS remains active)."
        ),
    }


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str = Form(default="hi"),
):
    if _WHISPER_BACKEND is None:
        raise HTTPException(
            status_code=503,
            detail={
                "configured": False,
                "fallback": "text_input",
                "message": "Whisper STT package is not installed on this server. Install 'faster-whisper' or use the text input fallback.",
            },
        )

    lang_code = "hi" if language.lower().startswith("hi") else "en"
    suffix = os.path.splitext(file.filename or "audio.webm")[1] or ".webm"
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")

    global _model_cache
    model_name = os.getenv("WHISPER_MODEL", "small")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = tmp.name

    try:
        if _WHISPER_BACKEND == "faster_whisper":
            from faster_whisper import WhisperModel  # type: ignore

            if _model_cache is None:
                _model_cache = WhisperModel(model_name, device="cpu", compute_type="int8")
            segments, info = _model_cache.transcribe(tmp_path, language=lang_code)
            text = " ".join(seg.text.strip() for seg in segments).strip()
            detected = info.language
        else:
            import whisper  # type: ignore

            if _model_cache is None:
                _model_cache = whisper.load_model(model_name)
            result = _model_cache.transcribe(tmp_path, language=lang_code)
            text = (result.get("text") or "").strip()
            detected = result.get("language", lang_code)
        return {
            "ok": True,
            "backend": _WHISPER_BACKEND,
            "language": detected,
            "transcript": text,
        }
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
