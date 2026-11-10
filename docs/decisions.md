# Decision log

Format: `YYYY-MM-DD · ID · Decision · Why · Who`. Architecture decisions also get an ADR in `docs/adr/` (list in docs/08 §9).

- 2026-11-10 · D-01..D-09 · Baseline decisions of the planning pack (see docs/00-overview.md) · Planning · Project owner
- 2026-11-10 · CR-001 · MVP demo moved to **14 Nov 2026**; 4-day demo sprint (docs/demo/00-mvp-demo-plan.md) overrides Sprint 1 until the demo · Supervisor/demo request · Project owner
- 2026-11-09 · D-02 · Local development uses a Docker stack in `docker/` (Postgres + GoTrue + Storage API + Kong) instead of the Supabase CLI; a real Supabase project is used for production testing · Project owner request; same Auth/Storage APIs and migrations · Project owner
- 2026-11-10 · R-6 · Prompt bumped to `analysis-v1.1`: user-entered title and participant names move from the system prompt to the user message (`<meeting_details>`); rules and schema unchanged; v1.0 kept for comparison. Eval scores to be recorded at the first real-key run · Security audit follow-up · Project owner
- 2026-11-10 · T-07 · DD-04 paid: DOCX/VTT/SRT parsers (own VTT/SRT parser; python-docx with zip-bomb pre-check, XXE off). DD-05 paid: server-side duration check at upload with `tinytag` (pure Python, MIT) instead of ffprobe, so the API image needs no ffmpeg/subprocess on untrusted files · Owner request for a complete local MVP · Project owner
- 2026-11-10 · CR-002 · Owner request: complete local production-grade MVP for this week's presentation. Added beyond the demo IN column: password reset (AUTH-03), account deletion + Settings (AUTH-05), DOCX/VTT/SRT (ING-03), My Tasks (TSK-02), meetings search (HIS-02); everything runs locally in Docker until migration to a Supabase project. Durable jobs (DD-01) stay deferred to Sprint 1 · Project owner · Project owner
- 2026-11-10 · SEC-v2 · API logs in as least-privilege `meetwise_app` (no superuser); user requests `set local role meetwise_api`; browser roles have no table/storage access; account deletion via SECURITY DEFINER functions · Security audit v2 · Project owner
- 2026-11-10 · T-08 · Durable job queue (ADR-006) replaces BackgroundTasks: jobs enqueued atomically with the meeting change, claimed with FOR UPDATE SKIP LOCKED, lease + heartbeat, automatic retry with backoff for provider outages, crash recovery and self-heal by a sweeper, one active job per meeting, BR-06 in the claim query. Dedicated `worker` service locally; in-process worker for single-service deploys · Owner request (R-2) · Project owner
- 2026-11-10 · RR-3 · Local stack serves one browser origin: the web nginx proxies `/api` and `/auth/v1` (CSP `connect-src 'self'`, real client IP forwarded to the auth limiter, auth email links on the app origin); opt-in HTTPS on `localhost:5443` with a local certificate, no HSTS on localhost. Cloud deploy (Vercel + Render) keeps separate origins with CORS · Security audit v2 follow-up · Project owner
- 2026-11-10 · RR-4 · Container images pinned by digest; Dependabot weekly grouped updates. CI secrets scan uses the gitleaks CLI (MIT, checksum-pinned) because gitleaks-action needs a paid licence for organisation repos · Security audit v2 follow-up · Project owner
- 2026-11-10 · RR-7 · Sessions: tab-scoped by default (sessionStorage), opt-in "Keep me signed in" (localStorage); 30-minute idle sign-out for tab sessions (E-AUTH-07 added to FSD §5); access tokens 15 min; refresh-token reuse interval 10 s; GoTrue session inactivity 7 days and timebox 30 days. Opening the app in a new tab asks to sign in again unless "Keep me signed in" is ticked · Security audit v2 follow-up · Project owner
- 2026-11-10 · RR-5 · (a) TOTP two-step verification via GoTrue MFA: optional per user (Settings), code step on `/mfa`, API refuses aal1 tokens for users with a verified factor through a parameterless SECURITY DEFINER function (migration …0008). (b) Breached-password check with GoTrue's HIBP integration (only a 5-character SHA-1 prefix leaves the machine), fail open so an outage cannot block sign-up. (c) Optional ClamAV scan of uploaded files over clamd INSTREAM (compose override, `./meetwise up --scan`), fail closed when on; ClamAV (GPL-2.0) runs as a separate service, not linked. New FSD codes E-AUTH-05/06/08, E-UPL-06 · Security audit v2 follow-up · Project owner

## Demo debt (shortcuts taken for 14 Nov; pay down in Sprint 1, 16–29 Nov)

| ID | Shortcut | Proper solution | Pay down by |
| --- | --- | --- | --- |
| DD-01 | FastAPI BackgroundTasks for processing — **paid 10 Nov (T-08)** | Durable `jobs` table + worker loop (ADR-006) | Sprint 1 |
| DD-02 | Audio uploaded through the API (≤ 25 MB); the worker downloads it from storage and uploads it to AssemblyAI's upload endpoint (works with local storage) | Signed direct-to-storage upload (ADR-003) | Sprint 1 |
| DD-03 | Single LLM call, no chunking (≤ 30 min) | Chunk + merge pipeline (docs/08 §5.2), 60-min cap | Sprint 2 |
| DD-04 | TXT/paste only — **paid 10 Nov (T-07)** | DOCX/VTT/SRT parsers (ING-03) | Sprint 1 |
| DD-05 | No ffprobe duration check (client-side + provider duration) — **paid 10 Nov (T-07, tinytag)** | Server duration check (ING-05) | Sprint 1 |
| DD-06 | Email confirmation off in Supabase | Turn on before any external user | Before pilot |
| DD-07 | Manual two-user isolation check only — **paid** (automated cross-user tests run in CI) | Automated cross-user tests TC-02..04 in CI | Sprint 1 |
