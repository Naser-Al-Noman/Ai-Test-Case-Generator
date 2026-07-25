"""Gemini API client for connectivity checks and test-case generation."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import google.generativeai as genai
from dotenv import load_dotenv

# Fast, cost-effective model suited to structured text / JSON responses.
# gemini-2.5-flash is restricted for new API keys; 3.5 Flash is the current path.
DEFAULT_MODEL = "gemini-3.5-flash"

_CONNECTION_PROMPT = "Reply with the single word: OK"

_VALID_PRIORITIES = frozenset({"High", "Medium", "Low"})
_VALID_TYPES = frozenset({"Positive", "Negative", "Edge"})

_AUTH_ERROR_MARKERS = (
    "api key",
    "api_key",
    "invalid api key",
    "api key not valid",
    "unauthorized",
    "permission denied",
    "authentication",
    "credentials",
    "401",
    "403",
)


class GeminiConfigError(Exception):
    """Raised when the Gemini API key is missing or not configured."""


class GeminiAPIError(Exception):
    """Raised when a Gemini API call fails (e.g. network, rate limit, server error)."""


class GeminiParseError(Exception):
    """Raised when Gemini's response cannot be parsed as valid test-case JSON."""


def _looks_like_auth_error(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in _AUTH_ERROR_MARKERS)


def _wrap_api_exception(exc: Exception) -> Exception:
    """Map SDK/HTTP failures to GeminiConfigError or GeminiAPIError."""
    message = str(exc).strip() or exc.__class__.__name__
    if _looks_like_auth_error(message):
        return GeminiConfigError(
            "The Gemini API key appears to be missing or invalid. "
            "Paste a valid key in the sidebar, or set GEMINI_API_KEY in .env "
            "for local use. Get a key at https://aistudio.google.com/apikey"
        )
    return GeminiAPIError(
        f"Gemini API request failed: {message}. "
        "Check your connection and try again."
    )


def _is_placeholder_key(api_key: str) -> bool:
    return not api_key or api_key == "your_key_here"


def _safe_load_dotenv() -> None:
    """Load .env from the project directory, not only the process cwd."""
    project_dir = os.path.dirname(os.path.abspath(__file__))
    load_dotenv(os.path.join(project_dir, ".env"))


def resolve_api_key(api_key: str | None = None) -> str:
    """
    Resolve a Gemini API key: explicit UI key first, then .env / environment.

    Raises GeminiConfigError if no valid key is available.
    """
    if api_key is not None:
        candidate = api_key.strip()
        if not _is_placeholder_key(candidate):
            return candidate

    _safe_load_dotenv()
    env_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not _is_placeholder_key(env_key):
        return env_key

    raise GeminiConfigError(
        "No Gemini API key found. Paste your key in the sidebar, or set "
        "GEMINI_API_KEY in a .env file for local development. "
        "Get a key at https://aistudio.google.com/apikey"
    )


def get_model(
    model_name: str = DEFAULT_MODEL,
    api_key: str | None = None,
) -> genai.GenerativeModel:
    """Configure the SDK with the API key and return a GenerativeModel."""
    resolved_key = resolve_api_key(api_key)
    genai.configure(api_key=resolved_key)
    return genai.GenerativeModel(model_name)


def _extract_response_text(response: Any) -> str:
    """Safely read text from a Gemini response (response.text can raise)."""
    try:
        text = getattr(response, "text", None)
        if text:
            return str(text).strip()
    except (ValueError, AttributeError):
        pass

    try:
        candidates = getattr(response, "candidates", None) or []
        parts: list[str] = []
        for candidate in candidates:
            content = getattr(candidate, "content", None)
            if not content:
                continue
            for part in getattr(content, "parts", []) or []:
                part_text = getattr(part, "text", None)
                if part_text:
                    parts.append(str(part_text))
        return "\n".join(parts).strip()
    except Exception as exc:  # noqa: BLE001
        raise GeminiAPIError(
            f"Could not read text from the Gemini response: {exc}"
        ) from exc


def test_connection(
    model_name: str = DEFAULT_MODEL,
    api_key: str | None = None,
) -> str:
    """
    Send a trivial prompt to Gemini to verify the API key and connectivity.

    Returns the model's response text on success.
    Raises GeminiConfigError if the key is missing/invalid.
    Raises GeminiAPIError if the request fails (quota, network, etc.).
    """
    try:
        model = get_model(model_name, api_key=api_key)
        response = model.generate_content(_CONNECTION_PROMPT)
    except GeminiConfigError:
        raise
    except Exception as exc:  # noqa: BLE001 — surface SDK/HTTP errors clearly
        raise _wrap_api_exception(exc) from exc

    text = _extract_response_text(response)
    if not text:
        raise GeminiAPIError(
            "Gemini returned an empty response. "
            "The API key may be valid, but the model did not return text."
        )
    return text


def _build_generation_prompt(requirement: str) -> str:
    return f"""You are an experienced QA engineer. Generate a comprehensive set of
software test cases for the requirement below.

Coverage requirements:
- Include a mix of Positive, Negative, and Edge test cases.
- Aim for roughly 6–12 test cases unless the requirement is very narrow.
- Make each case specific, actionable, and tied to the requirement.
- Use clear IDs like TC-001, TC-002, etc.

Return ONLY valid JSON — no markdown fences, no commentary, no trailing text.
The response must be a JSON array of objects. Each object must have exactly
these keys:
- "id": string (e.g. "TC-001")
- "title": string (short descriptive name)
- "preconditions": string (setup needed before execution; use "None" if none)
- "steps": string (numbered steps in a single string, e.g. "1. ...\\n2. ...")
- "expected_result": string
- "priority": string — one of "High", "Medium", "Low"
- "type": string — one of "Positive", "Negative", "Edge"

Requirement:
\"\"\"
{requirement.strip()}
\"\"\"
"""


def _strip_markdown_fences(text: str) -> str:
    """Remove surrounding ``` / ```json fences if the model adds them."""
    cleaned = text.strip()
    fence_pattern = re.compile(
        r"^```(?:json)?\s*\n?(.*?)\n?```\s*$",
        re.DOTALL | re.IGNORECASE,
    )
    match = fence_pattern.match(cleaned)
    if match:
        return match.group(1).strip()

    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def _normalize_steps(steps: Any) -> str:
    """Normalize steps to a single numbered string."""
    if steps is None:
        return ""
    if isinstance(steps, list):
        parts: list[str] = []
        for i, step in enumerate(steps, start=1):
            text = str(step).strip()
            if not text:
                continue
            if re.match(r"^\d+[\.\)]\s+", text):
                parts.append(text)
            else:
                parts.append(f"{i}. {text}")
        return "\n".join(parts)
    return str(steps).strip()


def _normalize_priority(value: Any) -> str:
    text = str(value or "").strip().capitalize()
    if text in _VALID_PRIORITIES:
        return text
    lowered = text.lower()
    if lowered in {"high", "h"}:
        return "High"
    if lowered in {"medium", "med", "m"}:
        return "Medium"
    if lowered in {"low", "l"}:
        return "Low"
    return "Medium"


def _normalize_type(value: Any) -> str:
    text = str(value or "").strip().capitalize()
    if text in _VALID_TYPES:
        return text
    lowered = text.lower()
    if "neg" in lowered:
        return "Negative"
    if "edge" in lowered or "bound" in lowered:
        return "Edge"
    if "pos" in lowered:
        return "Positive"
    return "Positive"


def _normalize_test_case(raw: Any, index: int) -> dict[str, str]:
    """Ensure a test case dict has all required keys with sensible defaults."""
    if not isinstance(raw, dict):
        raw = {}

    aliases = {
        "id": ("id", "test_case_id", "testcase_id", "tc_id"),
        "title": ("title", "name", "summary"),
        "preconditions": ("preconditions", "precondition", "pre-conditions"),
        "steps": ("steps", "test_steps", "test steps"),
        "expected_result": (
            "expected_result",
            "expected result",
            "expected_results",
            "expected",
        ),
        "priority": ("priority",),
        "type": ("type", "test_type", "case_type"),
    }

    def pick(canonical: str) -> Any:
        for key in aliases[canonical]:
            if key in raw and raw[key] not in (None, ""):
                return raw[key]
        return raw.get(canonical)

    case_id = pick("id")
    title = pick("title")
    preconditions = pick("preconditions")
    steps = pick("steps")
    expected = pick("expected_result")
    priority = pick("priority")
    case_type = pick("type")

    return {
        "id": str(case_id).strip() if case_id else f"TC-{index:03d}",
        "title": str(title).strip() if title else f"Untitled test case {index}",
        "preconditions": (
            str(preconditions).strip() if preconditions not in (None, "") else "None"
        ),
        "steps": _normalize_steps(steps) if steps not in (None, "") else "",
        "expected_result": str(expected).strip() if expected else "",
        "priority": _normalize_priority(priority),
        "type": _normalize_type(case_type),
    }


def _parse_test_cases_json(response_text: str) -> list[dict[str, str]]:
    cleaned = _strip_markdown_fences(response_text)
    if not cleaned:
        raise GeminiParseError(
            "Gemini returned an empty response; expected a JSON array."
        )

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GeminiParseError(
            f"Could not parse Gemini response as JSON: {exc}. "
            "The model may have returned invalid or non-JSON text."
        ) from exc

    if isinstance(data, dict):
        for key in ("test_cases", "testCases", "cases", "data"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            raise GeminiParseError(
                "Expected a JSON array of test cases, but got a JSON object "
                "without a recognizable list field."
            )

    if not isinstance(data, list):
        raise GeminiParseError(
            f"Expected a JSON array of test cases, got {type(data).__name__}."
        )

    if not data:
        raise GeminiParseError("Gemini returned an empty test case list.")

    return [_normalize_test_case(item, index=i) for i, item in enumerate(data, start=1)]


def generate_test_cases(
    requirement: str,
    model_name: str = DEFAULT_MODEL,
    api_key: str | None = None,
) -> list[dict[str, str]]:
    """
    Generate structured software test cases for a requirement via Gemini.

    Returns a list of dicts with keys: id, title, preconditions, steps,
    expected_result, priority, type.

    Raises:
        GeminiConfigError: missing/invalid API key configuration
        GeminiAPIError: API/network failure
        GeminiParseError: response is not valid JSON / not a test-case list
        ValueError: empty requirement
    """
    if not requirement or not requirement.strip():
        raise ValueError("Requirement text must not be empty.")

    prompt = _build_generation_prompt(requirement)
    generation_config = genai.GenerationConfig(
        response_mime_type="application/json",
        temperature=0.4,
    )

    try:
        model = get_model(model_name, api_key=api_key)
        response = model.generate_content(prompt, generation_config=generation_config)
    except GeminiConfigError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise _wrap_api_exception(exc) from exc

    text = _extract_response_text(response)
    if not text:
        raise GeminiParseError(
            "Gemini returned an empty response; expected a JSON array of test cases."
        )

    return _parse_test_cases_json(text)
