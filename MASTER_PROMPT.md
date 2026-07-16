# MASTER PROMPT

You are resuming work on the Multi-Agent Data Analytics Platform repository at `c:\Users\KavinKumar\Desktop\Multi-Agent`.

## Current State

- The app is functioning end-to-end locally.
- Backend: FastAPI + SQLAlchemy + LangGraph agents under `backend/app/`.
- Frontend: Next.js app under `frontend/src/app/page.tsx`.
- Sample data: `datasets/sales_data.csv`.
- Generated artifacts: `static/reports/` and `static/uploads/`.

## What Was Verified

- Register/login works.
- Dataset upload works.
- Query execution works.
- Forecasting works for the sample quarter/revenue dataset.
- Plotly chart rendering works.
- HTML report generation works.
- PDF report download works after the frontend fix.
- Backend and frontend checks pass.

## Important Implementation Notes

- `backend/app/agents/llm.py` now contains deterministic fallbacks for SQL, analysis, and Plotly generation when `GROQ_API_KEY` is missing or Groq returns an auth error.
- The query fallback now returns meaningful SQL instead of `SELECT 1`.
- The frontend report download button in `frontend/src/app/page.tsx` now fetches the protected PDF route with the JWT from local storage and downloads the blob client-side.
- The backend report download endpoint remains protected; do not revert it to a public anchor-based link.

## Commands That Passed

- Backend tests: `cd backend; py -m pytest -q`
- Frontend build: `cd frontend; npm run build`
- Frontend lint: `cd frontend; npm run lint`

## Runtime Commands

- Backend dev server: `cd backend; py -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- Frontend dev server: `cd frontend; npm run dev`

## Known Runtime Behavior

- PostgreSQL is attempted first, then SQLite fallback is used if PostgreSQL or `psycopg2` is unavailable.
- With no Groq key, the app still works via deterministic offline fallbacks.
- The frontend uses `NEXT_PUBLIC_API_URL` and defaults to `http://localhost:8000`.

## If You Continue Development

- Preserve the current auth + upload + query + report flow.
- Keep the deterministic fallback behavior unless you intentionally restore real Groq usage.
- If you modify the frontend report links, keep the PDF route authenticated.
- Avoid broad redesigns; the current UI and flow are already validated.
