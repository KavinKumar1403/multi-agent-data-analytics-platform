import json
import logging
import time
from typing import Any, Dict, Optional

import requests

from app.config import settings

logger = logging.getLogger("app.agents.llm")


def _build_gemini_url() -> str:
    # Gemini API (Generative Language) REST endpoint
    return "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"


def _retryable_request(
    method: str,
    url: str,
    *,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    timeout_s: int,
    retries: int,
) -> requests.Response:
    last_exc: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            resp = requests.request(method, url, headers=headers, json=payload, timeout=timeout_s)
            # Retry on transient 5xx
            if 500 <= resp.status_code < 600:
                time.sleep(0.5 * (2**attempt))
                continue
            return resp
        except Exception as e:  # network/timeout
            last_exc = e
            time.sleep(0.5 * (2**attempt))

    # If we exhaust retries due to exceptions, surface the last one.
    if last_exc:
        raise last_exc
    raise RuntimeError("Request failed after retries")


class GeminiClient:
    def __init__(self, api_key: str, *, timeout_s: int = 45, retries: int = 2):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing")
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.retries = retries

    def generate_content(
        self,
        *,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
    ) -> str:
        url = _build_gemini_url()

        # The REST API supports both plain text and parts.
        # If system_instruction is provided, we prepend it as a first part.
        contents: list = []
        parts: list = []
        if system_instruction:
            parts.append({"text": system_instruction})
        parts.append({"text": prompt})
        contents.append({"role": "user", "parts": parts})

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.1,
            },
        }

        if json_mode:
            payload["generationConfig"]["response_mime_type"] = "application/json"

        headers = {
            "Content-Type": "application/json",
        }

        # API key can be sent as a query string or header. For reliability with
        # this REST endpoint, we attach it as a query param.
        url = f"{url}?key={self.api_key}"

        resp = _retryable_request(
            "POST",
            url,
            headers=headers,
            payload=payload,
            timeout_s=self.timeout_s,
            retries=self.retries,
        )

        if resp.ok:
            data = resp.json()
            # Typical shape: { "candidates": [ { "content": { "parts": [ {"text": "..."} ] } } ] }
            try:
                return data["candidates"][0]["content"]["parts"][0].get("text", "").strip()
            except Exception:
                # Fallback: return raw JSON text if structure differs
                return json.dumps(data)

        # Structured error
        try:
            err = resp.json()
        except Exception:
            err = {"error": {"message": resp.text}}

        # If auth fails (401/403), return deterministic fallback so the
        # rest of the app can still be exercised.
        if resp.status_code in (401, 403):
            # Bubble up an auth-specific exception type so call_gemini can
            # fall back gracefully.
            raise PermissionError(f"Gemini auth failed {resp.status_code}: {err}")

        raise RuntimeError(f"Gemini REST error {resp.status_code}: {err}")




_gemini_client: Optional[GeminiClient] = None
# Initialize only when API key is actually present.
# When missing, keep _gemini_client as None so call_gemini can fall back.
if getattr(settings, "GEMINI_API_KEY", None):
    try:
        _gemini_client = GeminiClient(settings.GEMINI_API_KEY)
    except Exception as e:
        logger.error(f"Failed to initialize GeminiClient: {e}")
        _gemini_client = None



def call_gemini(prompt: str, system_instruction: Optional[str] = None, json_mode: bool = False) -> str:
    """Centralized Gemini call wrapper.

    If Gemini is not configured, returns deterministic fallback responses so
    the rest of the pipeline can be exercised in local/dev E2E.
    """

    if _gemini_client is None:
        logger.warning(
            "Gemini client is not initialized (missing/invalid GEMINI_API_KEY). Returning fallback response."
        )
        if json_mode:
            return json.dumps({"data": [], "layout": {"title": "Fallback"}})
        return "SELECT 1"

    try:
        return _gemini_client.generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            json_mode=json_mode,
        )
    except Exception as e:
        # Auth / permission / REST failures should not break the entire pipeline in dev.
        # Gemini often returns a 401 with various auth error payloads; normalize to a fallback.
        logger.warning(f"Gemini call failed. Using fallback response. Error: {e}")
        if json_mode:
            return json.dumps({"data": [], "layout": {"title": "Fallback"}})
        return "SELECT 1"



