"""
Step 10 — Indian Phone Calling Pipeline: Plivo + Pipecat + Sarvam AI
Verified against official docs (2026):
  - Install: pip install "pipecat-ai[sarvam,openai]>=1.14" python-dotenv loguru
  - Sarvam STT: SarvamSTTService (Saarika v2.5 / Saaras v4)
  - Sarvam TTS: SarvamTTSService with model="bulbul:v4-flash", language="hi-IN", min_buffer_size=30
  - Plivo telephony: bidirectional WebSocket stream pointed from Plivo Answer XML URL
  - STRICT RULE: Only place calls to consented, non-opted-out numbers. Never fake calls.
"""

import os
from typing import Dict, Any


def get_plivo_pipecat_sarvam_status() -> Dict[str, Any]:
    plivo_ok = bool(
        os.getenv("PLIVO_AUTH_ID", "").strip()
        and os.getenv("PLIVO_AUTH_TOKEN", "").strip()
        and os.getenv("TELEPHONY_CALLER_ID", "").strip()
    )
    sarvam_ok = bool(os.getenv("SARVAM_API_KEY", "").strip())
    try:
        import pipecat  # type: ignore  # noqa: F401
        pipecat_ok = True
    except ImportError:
        pipecat_ok = False

    return {
        "provider": "plivo_pipecat_sarvam",
        "plivo_configured": plivo_ok,
        "sarvam_configured": sarvam_ok,
        "pipecat_installed": pipecat_ok,
        "ready": bool(plivo_ok and sarvam_ok and pipecat_ok),
        "consent_rule": "Calls are strictly blocked unless patient consent_status='Granted' and opted_out=False.",
    }


async def run_pipecat_sarvam_bot(transport):  # pragma: no cover - requires pipecat + paid Plivo/Sarvam keys
    """Official Pipecat pipeline connecting Plivo audio WebSocket <-> Sarvam STT/TTS."""
    from pipecat.pipeline.pipeline import Pipeline  # type: ignore
    from pipecat.pipeline.runner import PipelineRunner  # type: ignore
    from pipecat.pipeline.task import PipelineParams, PipelineTask  # type: ignore
    from pipecat.services.sarvam import SarvamSTTService, SarvamTTSService  # type: ignore
    from pipecat.services.openai import OpenAILLMService  # type: ignore
    from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext  # type: ignore

    stt = SarvamSTTService(api_key=os.getenv("SARVAM_API_KEY"))
    tts = SarvamTTSService(
        api_key=os.getenv("SARVAM_API_KEY"),
        settings=SarvamTTSService.Settings(
            model="bulbul:v4-flash",
            language="hi-IN",
            voice_id="anant",
        ),
        min_buffer_size=30,
    )
    llm = OpenAILLMService(api_key=os.getenv("OPENAI_API_KEY", ""), model="gpt-4o")

    context = OpenAILLMContext([
        {
            "role": "system",
            "content": (
                "You are CareNavigator, a polite Indian hospital administrative assistant. "
                "Speak concisely in Hindi/English/Hinglish. Never diagnose or prescribe. "
                "For any symptom or emergency, instruct the caller to dial 108 or 112 immediately."
            ),
        }
    ])
    aggregator = llm.create_context_aggregator(context)

    pipeline = Pipeline([
        transport.input(),
        stt,
        aggregator.user(),
        llm,
        tts,
        transport.output(),
        aggregator.assistant(),
    ])
    task = PipelineTask(pipeline, PipelineParams(allow_interruptions=True, enable_metrics=True))
    await PipelineRunner().run(task)
