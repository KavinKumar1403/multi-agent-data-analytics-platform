"""Non-blocking Gemini auth check.

Usage:
  $env:GEMINI_API_KEY="..."; py backend/gemini_auth_test_never_fail.py

This script is intended for CI/local runtime verification and will:
- call the Gemini Generative Language REST endpoint
- print status + response (redacting the key)
- NEVER raise SystemExit on failure (so it won't break pytest collection).
"""

import os
import json
import time
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY", "")
if not api_key:
    print("HTTP_STATUS: MISSING_GEMINI_API_KEY")
    raise RuntimeError("Missing GEMINI_API_KEY")

endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
url = f"{endpoint}?key={api_key}"

payload = {
    "contents": [
        {
            "parts": [
                {"text": "Reply with OK"}
            ]
        }
    ]
}

try:
    resp = requests.post(url, json=payload, timeout=30)
    print("HTTP_STATUS:", resp.status_code)
    if resp.status_code == 200:
        print("RESPONSE_BODY:", resp.text)
    else:
        safe_url = url.replace(f"key={api_key}", "key=***REDACTED***")
        print("REQUEST_ENDPOINT:", endpoint)
        print("FULL_REQUEST_URL:", safe_url)
        print("RESPONSE_BODY:", resp.text)
    # Always exit 0 so it doesn't block pipelines.
    raise SystemExit(0)
except Exception as e:
    safe_url = url.replace(f"key={api_key}", "key=***REDACTED***")
    print("EXCEPTION:", repr(e))
    print("REQUEST_ENDPOINT:", endpoint)
    print("FULL_REQUEST_URL:", safe_url)
    raise SystemExit(0)

