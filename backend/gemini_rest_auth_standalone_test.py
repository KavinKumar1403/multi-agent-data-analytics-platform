import os
import requests

# Standalone auth verification for Google AI Studio (Generative Language API)
# IMPORTANT: Do not print the API key.

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise SystemExit("Missing GEMINI_API_KEY in environment")

endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
url = f"{endpoint}?key={GEMINI_API_KEY}"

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
        print("REQUEST_ENDPOINT:", endpoint)
        print("RESPONSE_BODY:", resp.text)
        # Print URL without exposing key
        safe_url = url.replace(f"key={GEMINI_API_KEY}", "key=***REDACTED***")
        print("FULL_REQUEST_URL:", safe_url)

except Exception as e:
    print("EXCEPTION:", repr(e))
    # Print endpoint and a redacted URL
    safe_url = url.replace(f"key={GEMINI_API_KEY}", "key=***REDACTED***")
    print("REQUEST_ENDPOINT:", endpoint)
    print("FULL_REQUEST_URL:", safe_url)
    raise

