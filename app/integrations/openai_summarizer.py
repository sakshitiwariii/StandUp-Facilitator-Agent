import json
from pathlib import Path
from typing import Any

import httpx
from openai import OpenAI

from app.config import get_settings
from app.utils.logging import get_logger

log = get_logger(__name__)


def _load_system_prompt() -> str:
    system_path = Path(__file__).resolve().parent.parent / "prompts" / "standup_summary.txt"
    return system_path.read_text(encoding="utf-8")


def _parse_gemini_response(data: dict[str, Any]) -> str:
    """
    Parse a Gemini REST API response (generateContent endpoint).
    Response structure:
      { "candidates": [{ "content": { "parts": [{ "text": "..." }] } }] }
    """
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini did not return any candidates")
    first = candidates[0]
    content = first.get("content") or {}
    parts = content.get("parts") or []
    text_parts = [item.get("text", "") for item in parts if item.get("text")]
    result = "".join(text_parts).strip()
    if not result:
        raise RuntimeError("Gemini response did not contain text output")
    return result


def summarize_standup(activities_text: str) -> dict[str, Any]:
    settings = get_settings()
    system_prompt = _load_system_prompt()

    if settings.ai_provider == "gemini":
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        # Correct Gemini REST API endpoint (generateContent)
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent"
        )
        # Correct Gemini request payload format
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                f"{system_prompt}\n\nActivity items:\n{activities_text}"
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        params = {"key": settings.gemini_api_key}
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, json=payload, params=params)
            r.raise_for_status()
            raw_text = _parse_gemini_response(r.json())

        log.info("gemini_standup_generated", extra={"model": settings.gemini_model})
        return json.loads(raw_text)

    # --- OpenAI path ---
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")

    client = OpenAI(api_key=settings.openai_api_key)
    completion = client.chat.completions.create(
        model=settings.openai_model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Activity items:\n{activities_text}"},
        ],
        temperature=0.2,
    )
    raw = completion.choices[0].message.content or "{}"
    log.info("openai_standup_generated", extra={"model": settings.openai_model})
    return json.loads(raw)
