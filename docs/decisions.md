# Decision log

Format: `YYYY-MM-DD · ID · Decision · Why · Who`. Architecture decisions also get an ADR in `docs/adr/` (list in docs/08 §9).

- 2026-11-10 · D-01..D-09 · Baseline decisions of the planning pack (see docs/00-overview.md) · Planning · Project owner
- 2026-11-10 · CR-001 · MVP demo moved to **14 Nov 2026**; 4-day demo sprint (docs/demo/00-mvp-demo-plan.md) overrides Sprint 1 until the demo · Supervisor/demo request · Project owner
- 2026-11-09 · D-02 · Local development uses a Docker stack in `docker/` (Postgres + GoTrue + Storage API + Kong) instead of the Supabase CLI; a real Supabase project is used for production testing · Project owner request; same Auth/Storage APIs and migrations · Project owner
- 2026-11-10 · R-6 · Prompt bumped to `analysis-v1.1`: user-entered title and participant names move from the system prompt to the user message (`<meeting_details>`); rules and schema unchanged; v1.0 kept for comparison. Eval scores to be recorded at the first real-key run · Security audit follow-up · Project owner
- 2026-11-10 · T-07 · DD-04 paid: DOCX/VTT/SRT parsers (own VTT/SRT parser; python-docx with zip-bomb pre-check, XXE off). DD-05 paid: server-side duration check at upload with `tinytag` (pure Python, MIT) instead of ffprobe, so the API image needs no ffmpeg/subprocess on untrusted files · Owner request for a complete local MVP · Project owner

## Demo debt (shortcuts taken for 14 Nov; pay down in Sprint 1, 16–29 Nov)

| ID | Shortcut | Proper solution | Pay down by |
| --- | --- | --- | --- |
| DD-01 | FastAPI BackgroundTasks for processing | Durable `jobs` table + worker loop (ADR-006) | Sprint 1 |
| DD-02 | Audio uploaded through the API (≤ 25 MB); the worker downloads it from storage and uploads it to AssemblyAI's upload endpoint (works with local storage) | Signed direct-to-storage upload (ADR-003) | Sprint 1 |
| DD-03 | Single LLM call, no chunking (≤ 30 min) | Chunk + merge pipeline (docs/08 §5.2), 60-min cap | Sprint 2 |
| DD-04 | TXT/paste only | DOCX/VTT/SRT parsers (ING-03) | Sprint 1 |
| DD-05 | No ffprobe duration check (client-side + provider duration) | Server ffprobe check (ING-05) | Sprint 1 |
| DD-06 | Email confirmation off in Supabase | Turn on before any external user | Before pilot |
| DD-07 | Manual two-user isolation check only | Automated cross-user tests TC-02..04 in CI | Sprint 1 |
