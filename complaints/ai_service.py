"""
AI classification service for the MFI Complaints & Suggestions system.

Objective 1: "To identify a machine learning model that classifies
complaints and suggestions" — fulfilled here using the Google Gemini API
(gemini-2.5-flash) instead of a locally-trained model. Gemini is used as
a zero-shot / prompted classifier: no local training data or GPU needed,
and it natively understands English, Swahili, and mixed "Swanglish" text.
"""

import json
import re
import time
import logging

from django.conf import settings
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

VALID_CATEGORIES = {"COMPLAINT", "SUGGESTION"}
VALID_DEPARTMENTS = {"LOANS", "SAVINGS", "MOBILE_BANKING", "GENERAL"}
VALID_PRIORITIES = {"HIGH", "MEDIUM", "LOW"}

_client = None


def get_client():
    """Lazily create the Gemini client using the API key from settings/.env."""
    global _client
    if _client is None:
        api_key = getattr(settings, "GEMINI_API_KEY", None)
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add it to your .env file. "
                "Never hard-code API keys in source files."
            )
        _client = genai.Client(api_key=api_key)
    return _client


# --- Simple PII masking before anything leaves the server -----------------
# Masks things that look like phone numbers, account numbers, or national
# ID-style long digit sequences. This is a best-effort defensive layer for
# the project's data-privacy discussion, not a compliance guarantee.
_PHONE_RE = re.compile(r"\b(?:\+?255|0)\d{8,9}\b")
_LONG_NUMBER_RE = re.compile(r"\b\d{6,}\b")


def mask_pii(text: str) -> str:
    text = _PHONE_RE.sub("[PHONE_NUMBER]", text)
    text = _LONG_NUMBER_RE.sub("[ACCOUNT_NUMBER]", text)
    return text


def _clean_json_response(text: str) -> str:
    """Strip markdown code fences if Gemini wraps JSON in ```json ... ```."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE)
    return text.strip()


PROMPT_TEMPLATE = """You are an AI assistant for a Microfinance Institution (MFI) in Tanzania.
Analyze the following customer message. It may be in English, Swahili, or a mix of both.

Customer Message: "{message}"

Respond with ONLY a valid JSON object (no extra text, no markdown fences) containing exactly:
1. "category": one of "COMPLAINT" or "SUGGESTION"
2. "department": one of "LOANS", "SAVINGS", "MOBILE_BANKING", "GENERAL"
3. "priority": one of "HIGH", "MEDIUM", "LOW"
4. "draft_reply": a short, polite, professional acknowledgment message written in the
   SAME language the customer used (Swahili in, Swahili out; English in, English out).
"""


def analyze_ticket_with_gemini(ticket_text: str) -> dict:
    """
    Sends the (PII-masked) ticket text to Gemini and returns a dict with
    category, department, priority, draft_reply, response_time_ms, and error.
    Falls back to safe defaults if the API call or JSON parsing fails, so the
    rest of the system never breaks because of an AI/network hiccup.
    """
    safe_text = mask_pii(ticket_text)
    prompt = PROMPT_TEMPLATE.format(message=safe_text)

    result = {
        "category": "COMPLAINT",
        "department": "GENERAL",
        "priority": "MEDIUM",
        "draft_reply": (
            "Asante kwa ujumbe wako. Timu yetu itaufanyia kazi hivi karibuni. / "
            "Thank you for your message. Our team will look into it shortly."
        ),
        "response_time_ms": None,
        "error": "",
    }

    start = time.monotonic()
    try:
        client = get_client()
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)
        result["response_time_ms"] = elapsed_ms

        raw_text = response.text or ""
        clean_text = _clean_json_response(raw_text)
        parsed = json.loads(clean_text)

        category = str(parsed.get("category", "")).upper()
        department = str(parsed.get("department", "")).upper()
        priority = str(parsed.get("priority", "")).upper()
        draft_reply = parsed.get("draft_reply", "").strip()

        if category in VALID_CATEGORIES:
            result["category"] = category
        if department in VALID_DEPARTMENTS:
            result["department"] = department
        if priority in VALID_PRIORITIES:
            result["priority"] = priority
        if draft_reply:
            result["draft_reply"] = draft_reply

    except Exception as exc:  # noqa: BLE001 - we want to catch and log any failure
        result["response_time_ms"] = int((time.monotonic() - start) * 1000)
        result["error"] = f"{type(exc).__name__}: {exc}"
        logger.warning("Gemini classification failed, using fallback values: %s", result["error"])

    return result
