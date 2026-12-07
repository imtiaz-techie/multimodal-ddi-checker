"""Optional Google Gemini integration (vision OCR + grounded explanations).

The API key is read from the GEMINI_API_KEY environment variable. When it is not
set, `is_available()` is False and every caller uses its offline fallback, so the
application keeps working without a key.

Privacy: when Gemini is used, the prescription image or the retrieved monograph
excerpts are sent to Google's Gemini API. The UI tells the user this.
"""

from __future__ import annotations

import logging

from backend.app.core.config import get_settings

log = logging.getLogger("rxlens.gemini")

VISION_PROMPT = (
    "You are transcribing a medical prescription for a pharmacist to review. "
    "Write out ONLY the medicine lines exactly as written, one medicine per line, keeping "
    "the dosage form abbreviation (Tab, Cap, Syp, Inj...), name, strength, dose, frequency "
    "(e.g. 1+0+1) and duration. Do not add, correct, translate or guess medicine names. "
    "If a word is illegible write [illegible]. Do not include patient details or advice. "
    "If there are no medicines, reply with an empty response."
)


GEMINI_TIMEOUT_MS = 60_000


class GeminiUnavailable(RuntimeError):
    pass


def is_available() -> bool:
    return get_settings().gemini_configured


def _client():
    if not is_available():
        raise GeminiUnavailable("GEMINI_API_KEY is not set.")
    from google import genai  # imported lazily: optional dependency at runtime
    from google.genai import types

    # Never wait forever: after the timeout the caller falls back (Tesseract / extractive text).
    return genai.Client(api_key=get_settings().gemini_api_key,
                        http_options=types.HttpOptions(timeout=GEMINI_TIMEOUT_MS))


def transcribe_prescription(data: bytes, mime_type: str) -> str:
    """Send a prescription image/PDF to Gemini Vision and return the transcribed lines."""
    from google.genai import types

    client = _client()
    response = client.models.generate_content(
        model=get_settings().gemini_model,
        contents=[types.Part.from_bytes(data=data, mime_type=mime_type), VISION_PROMPT],
        config=types.GenerateContentConfig(temperature=0.0),
    )
    return (response.text or "").strip()


def generate_grounded_text(prompt: str) -> str:
    from google.genai import types

    client = _client()
    response = client.models.generate_content(
        model=get_settings().gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=600),
    )
    return (response.text or "").strip()
