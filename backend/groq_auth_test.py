"""Standalone Groq auth check.

Usage:
  $env:GROQ_API_KEY="..."; py backend/groq_auth_test.py

Calls the Groq OpenAI-compatible chat completions endpoint and prints the
HTTP status so you can verify the API key works before running the app.
"""
import os

import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise SystemExit("Missing GROQ_API_KEY in environment (after loading .env)")

endpoint = "https://api.groq.com/openai/v1/chat/completions"
payload = {
    "model": "llama-3.3-70b-versatile",
    "messages": [{"role": "user", "content": "Reply with the single word: ok"}],
    "temperature": 0,
}
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {GROQ_API_KEY}",
}

try:
    resp = requests.post(endpoint, json=payload, headers=headers, timeout=30)
    print("HTTP_STATUS:", resp.status_code)
    print("Endpoint:", endpoint)
    if resp.ok:
        data = resp.json()
        print("Response:", data["choices"][0]["message"]["content"].strip())
    else:
        print("Error body:", resp.text[:500])
except Exception as e:
    print("HTTP_STATUS: REQUEST_FAILED")
    print("Error:", e)
