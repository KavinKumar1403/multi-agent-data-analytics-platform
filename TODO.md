# TODO - E2E Validation & Production Readiness

## Phase 1: Repo audit & blocking issue identification
- [x] Inspect backend main/files/chat/reports/graph/sql_agent.
- [x] Run backend unit tests (`py -m pytest -q`).
- [x] Start FastAPI server.
- [x] Perform manual E2E flow: register/login, upload CSV.
- [ ] Identify first blocking runtime issue on chat query.

## Phase 2: Fix blocking runtime issue
- [x] Fix chat session creation bug causing `UNIQUE constraint failed: chat_sessions.id`.
- [ ] Re-run E2E chat query end-to-end.

## Phase 3: Validate full pipeline
- [ ] Confirm SQL generation/execution against created table.
- [ ] Confirm analytics + forecasting output.
- [ ] Confirm visualization returns Plotly JSON.
- [ ] Confirm report agent generates PDF/HTML and download endpoint works.
- [ ] Validate frontend rendering (Next.js) for returned payload.
- [ ] Fix frontend build/lint errors (TypeScript/ESLint) (current: page.tsx hoisting + any types).

## Phase 4: Final report
- [ ] Produce final report with E2E test results, artifacts/screenshots, remaining issues, completion percentage.

