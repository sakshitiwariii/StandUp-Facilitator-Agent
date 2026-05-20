import json
from datetime import datetime
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from app.config import get_settings
from app.utils.logging import get_logger

log = get_logger(__name__)


@retry(stop=stop_after_attempt(4), wait=wait_exponential_jitter(initial=1, max=20), reraise=True)
def send_whatsapp_text(to_e164: str, body: str) -> dict[str, Any]:
    settings = get_settings()

    provider = getattr(settings, "whatsapp_provider", "facebook")

    # Facebook / WhatsApp Cloud API
    if provider == "facebook":
        if not settings.whatsapp_phone_number_id or not settings.whatsapp_access_token:
            raise RuntimeError("WhatsApp (Facebook) is not configured (missing phone_number_id or access_token)")
        url = (
            f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
            f"{settings.whatsapp_phone_number_id}/messages"
        )
        headers = {
            "Authorization": f"Bearer {settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": to_e164,
            "type": "text",
            "text": {"preview_url": False, "body": body[:4096]},
        }
        with httpx.Client(timeout=45.0) as client:
            r = client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()
            log.info("whatsapp_sent_facebook", extra={"to": to_e164})
            return data

    # Twilio WhatsApp (e.g., Twilio sandbox)
    if provider == "twilio":
        if not (settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_whatsapp_from):
            raise RuntimeError("Twilio WhatsApp is not configured (missing account SID, auth token, or whatsapp_from)")
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
        data = {
            "From": settings.twilio_whatsapp_from if settings.twilio_whatsapp_from.startswith("whatsapp:") else f"whatsapp:{settings.twilio_whatsapp_from}",
            "To": to_e164 if to_e164.startswith("whatsapp:") else f"whatsapp:{to_e164}",
            "Body": body[:1600],
        }
        with httpx.Client(timeout=45.0, auth=(settings.twilio_account_sid, settings.twilio_auth_token)) as client:
            r = client.post(url, data=data)
            r.raise_for_status()
            resp = r.json()
            log.info("whatsapp_sent_twilio", extra={"to": to_e164})
            return resp

    raise RuntimeError(f"Unsupported WhatsApp provider: {provider}")
