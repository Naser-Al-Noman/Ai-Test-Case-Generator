"""Gemini API client for connectivity checks and future generation calls."""

from __future__ import annotations

import os

import google.generativeai as genai
from dotenv import load_dotenv

# Fast, cost-effective model suited to structured text / JSON responses.
# gemini-2.5-flash is restricted for new API keys; 3.5 Flash is the current path.
DEFAULT_MODEL = "gemini-3.5-flash"

_CONNECTION_PROMPT = "Reply with the single word: OK"


class GeminiConfigError(Exception):
    """Raised when the Gemini API key is missing or not configured."""


class GeminiAPIError(Exception):
    """Raised when a Gemini API call fails (e.g. invalid key or network error)."""


def _load_api_key() -> str:
    """Load GEMINI_API_KEY from the environment (via .env if present)."""
    load_dotenv()
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()

    if not api_key or api_key == "your_key_here":
        raise GeminiConfigError(
            "GEMINI_API_KEY is missing or not set. "
            "Copy .env.example to .env and add a key from "
            "https://aistudio.google.com/apikey"
        )
    return api_key


def get_model(model_name: str = DEFAULT_MODEL) -> genai.GenerativeModel:
    """Configure the SDK with the API key and return a GenerativeModel."""
    api_key = _load_api_key()
    genai.configure(api_key=api_key)
    return genai.GenerativeModel(model_name)


def test_connection(model_name: str = DEFAULT_MODEL) -> str:
    """
    Send a trivial prompt to Gemini to verify the API key and connectivity.

    Returns the model's response text on success.
    Raises GeminiConfigError if the key is missing.
    Raises GeminiAPIError if the request fails (invalid key, quota, network, etc.).
    """
    try:
        model = get_model(model_name)
        response = model.generate_content(_CONNECTION_PROMPT)
    except GeminiConfigError:
        raise
    except Exception as exc:  # noqa: BLE001 — surface SDK/HTTP errors clearly
        message = str(exc).strip() or exc.__class__.__name__
        raise GeminiAPIError(
            f"Gemini API request failed: {message}. "
            "Check that GEMINI_API_KEY is valid and that you have API access."
        ) from exc

    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise GeminiAPIError(
            "Gemini returned an empty response. "
            "The API key may be valid, but the model did not return text."
        )
    return text
