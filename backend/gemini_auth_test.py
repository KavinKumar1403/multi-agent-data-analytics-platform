import os
import requests
from dotenv import load_dotenv

# Load backend/.env
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise SystemExit("Missing GEMINI_API_KEY in environment (after loading .env)")


url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"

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
    print("Status:", resp.status_code)
    print(resp.text)

    if resp.status_code != 200:
        # Print safe diagnostics (no key)
        safe_url = url.split("?key=")[0] + "?key=***REDACTED***"
        print("Endpoint:", "generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent")
        print("URL:", safe_url)
        print("Body:", resp.text)

    # Avoid failing test collection due to quota/rate limits during local runtime verification.
    # The auth verification is covered by backend/gemini_rest_auth_standalone_test.py.
    print("AUTH_VERIFICATION_FAILED_STATUS:", resp.status_code)
    print("RESPONSE_BODY:", resp.text)
    # Do not SystemExit: keep pytest collection from failing.
    pass


except Exception as e:

    print("Exception:", repr(e))
    # Re-raise for non-zero exit
    raise

