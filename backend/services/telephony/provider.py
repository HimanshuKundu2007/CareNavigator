"""
Interchangeable Indian Telephony / SIP Provider Layer.
Supports:
  - Plivo (India-compliant SIP & voice API)
  - Exotel (India-compliant voice API & virtual numbers)
  - LiveKit SIP Trunk (connects real Indian phone numbers to LiveKit Agents)
  - UnconfiguredProvider (honest fallback — NEVER pretends a real call was placed)

All credentials come strictly from environment variables.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import hmac
import os
import re
from typing import Optional
import httpx
from config import (
    get_indian_caller_id,
    get_sip_provider,
    get_sip_trunk_id,
    get_webhook_secret,
    is_livekit_configured,
)

INDIAN_MOBILE_REGEX = re.compile(r"^\+91[6-9]\d{9}$")


def normalize_indian_phone(phone: str) -> str:
    digits = re.sub(r"[^\d+]", "", phone.strip())
    if digits.startswith("+91") and len(digits) == 13:
        return digits
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    if digits.startswith("0") and len(digits) == 11:
        return f"+91{digits[1:]}"
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    return digits


def is_valid_indian_mobile(phone: str) -> bool:
    return bool(INDIAN_MOBILE_REGEX.match(normalize_indian_phone(phone)))


def verify_webhook_signature(payload_bytes: bytes, signature_header: Optional[str]) -> bool:
    """Verify HMAC-SHA256 webhook signature when TELEPHONY_WEBHOOK_SECRET is configured."""
    secret = get_webhook_secret()
    if not secret:
        # In local unconfigured mode, disallow spoofed provider webhooks unless explicitly tested
        return False
    if not signature_header:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


@dataclass
class CallResult:
    ok: bool
    provider: str
    status: str  # initiated / failed / unconfigured
    provider_call_id: Optional[str] = None
    error: Optional[str] = None


class TelephonyProvider(ABC):
    name: str

    @abstractmethod
    def place_outbound_call(self, to_number: str, call_id: int, language: str = "Hindi") -> CallResult:
        raise NotImplementedError


class UnconfiguredProvider(TelephonyProvider):
    name = "none"

    def place_outbound_call(self, to_number: str, call_id: int, language: str = "Hindi") -> CallResult:
        return CallResult(
            ok=False,
            provider="none",
            status="unconfigured",
            error=(
                "No Indian SIP/telephony provider is configured. Set SIP_PROVIDER to 'plivo', 'exotel', "
                "or 'livekit_sip' with valid KYC-approved credentials in backend/.env. "
                "No real phone call was placed. Browser voice assistant remains fully usable."
            ),
        )


class PlivoProvider(TelephonyProvider):
    name = "plivo"

    def place_outbound_call(self, to_number: str, call_id: int, language: str = "Hindi") -> CallResult:
        auth_id = os.getenv("PLIVO_AUTH_ID", "").strip()
        auth_token = os.getenv("PLIVO_AUTH_TOKEN", "").strip()
        caller_id = get_indian_caller_id()
        webhook_base = os.getenv("TELEPHONY_WEBHOOK_BASE_URL", "").strip().rstrip("/")
        if not (auth_id and auth_token and caller_id):
            return CallResult(ok=False, provider=self.name, status="unconfigured", error="Missing Plivo credentials in backend/.env.")

        answer_url = f"{webhook_base}/api/calls/webhook/plivo?call_id={call_id}&lang={language}" if webhook_base else ""
        if not answer_url:
            return CallResult(ok=False, provider=self.name, status="unconfigured", error="Missing TELEPHONY_WEBHOOK_BASE_URL for Plivo callback.")

        try:
            url = f"https://api.plivo.com/v1/Account/{auth_id}/Call/"
            res = httpx.post(
                url,
                auth=(auth_id, auth_token),
                json={
                    "from": caller_id,
                    "to": to_number,
                    "answer_url": answer_url,
                    "answer_method": "POST",
                },
                timeout=15.0,
            )
            if res.status_code in (200, 201):
                data = res.json()
                return CallResult(
                    ok=True,
                    provider=self.name,
                    status="initiated",
                    provider_call_id=data.get("request_uuid"),
                )
            return CallResult(ok=False, provider=self.name, status="failed", error=f"Plivo API {res.status_code}: {res.text[:240]}")
        except Exception as exc:
            return CallResult(ok=False, provider=self.name, status="failed", error=str(exc))


class ExotelProvider(TelephonyProvider):
    name = "exotel"

    def place_outbound_call(self, to_number: str, call_id: int, language: str = "Hindi") -> CallResult:
        api_key = os.getenv("EXOTEL_API_KEY", "").strip()
        api_token = os.getenv("EXOTEL_API_TOKEN", "").strip()
        sid = os.getenv("EXOTEL_SID", "").strip()
        subdomain = os.getenv("EXOTEL_SUBDOMAIN", "api.exotel.com").strip()
        caller_id = get_indian_caller_id()
        webhook_base = os.getenv("TELEPHONY_WEBHOOK_BASE_URL", "").strip().rstrip("/")
        if not (api_key and api_token and sid and caller_id):
            return CallResult(ok=False, provider=self.name, status="unconfigured", error="Missing Exotel credentials in backend/.env.")

        try:
            url = f"https://{api_key}:{api_token}@{subdomain}/v1/Accounts/{sid}/Calls/connect.json"
            payload = {
                "From": to_number,
                "CallerId": caller_id,
                "CustomField": f"carenavigator_call_{call_id}_{language}",
            }
            if webhook_base:
                payload["StatusCallback"] = f"{webhook_base}/api/calls/webhook/exotel"
            res = httpx.post(url, data=payload, timeout=15.0)
            if res.status_code in (200, 201):
                data = res.json()
                call_obj = data.get("Call", {})
                return CallResult(
                    ok=True,
                    provider=self.name,
                    status="initiated",
                    provider_call_id=call_obj.get("Sid"),
                )
            return CallResult(ok=False, provider=self.name, status="failed", error=f"Exotel API {res.status_code}: {res.text[:240]}")
        except Exception as exc:
            return CallResult(ok=False, provider=self.name, status="failed", error=str(exc))


class LiveKitSIPProvider(TelephonyProvider):
    name = "livekit_sip"

    def place_outbound_call(self, to_number: str, call_id: int, language: str = "Hindi") -> CallResult:
        trunk_id = get_sip_trunk_id()
        caller_id = get_indian_caller_id()
        if not (is_livekit_configured() and trunk_id and caller_id):
            return CallResult(
                ok=False,
                provider=self.name,
                status="unconfigured",
                error="Missing LIVEKIT_URL / LIVEKIT_API_KEY / LIVEKIT_API_SECRET / LIVEKIT_SIP_TRUNK_ID / TELEPHONY_CALLER_ID.",
            )
        try:
            from livekit import api as lk_api  # type: ignore  # optional dep in requirements-voice.txt
            import asyncio

            async def _dial():
                client = lk_api.LiveKitAPI()
                try:
                    req = lk_api.CreateSIPParticipantRequest(
                        sip_trunk_id=trunk_id,
                        sip_call_to=to_number,
                        room_name=f"carenav-call-{call_id}",
                        participant_identity=f"patient-{call_id}",
                        participant_name="Patient",
                    )
                    resp = await client.sip.create_sip_participant(req)
                    return resp.sip_call_id
                finally:
                    await client.aclose()

            sip_call_id = asyncio.run(_dial())
            return CallResult(ok=True, provider=self.name, status="initiated", provider_call_id=sip_call_id)
        except ImportError:
            return CallResult(
                ok=False,
                provider=self.name,
                status="unconfigured",
                error="livekit-api is not installed yet. Install backend/requirements-voice.txt to enable LiveKit SIP dialing.",
            )
        except Exception as exc:
            return CallResult(ok=False, provider=self.name, status="failed", error=str(exc))


def get_telephony_provider() -> TelephonyProvider:
    provider = get_sip_provider()
    if provider == "plivo":
        return PlivoProvider()
    if provider == "exotel":
        return ExotelProvider()
    if provider == "livekit_sip":
        return LiveKitSIPProvider()
    return UnconfiguredProvider()

