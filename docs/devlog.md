# Dev log

One line per working session: `- YYYY-MM-DD — Done: … | Next: … | Blocked: … | Demo debt added: …`

- 2026-11-10 — Done: planning pack, repo setup, demo plan (CR-001) | Next: Day 0 setup (accounts, keys, record demo audio) then D-01 | Blocked: — | Demo debt added: —
- 2026-11-09 — Done: D-01 scaffold (backend uv/FastAPI/ruff/pytest + /api/health; frontend Vite React 19 TS strict, Tailwind v4, Router, TanStack Query, supabase-js; lint/type/test/build green) | Next: D-02 | Blocked: — | Demo debt added: —
- 2026-11-09 — Done: D-02 local Supabase-compatible Docker stack (docker/: Postgres 16 + GoTrue + Storage API + Kong), migration applied, RLS/storage/18+ checks pass via docker/scripts/verify.sh, CI database job | Next: D-03 | Blocked: cloud `supabase db push` needs the real project (owner, later) | Demo debt added: —
- 2026-11-09 — Done: D-03 backend core (settings with PRV-05 production guard, Supabase JWT dependency HS256/JWKS, RLS-aware per-request DB session, uniform error shape + request IDs + allow-list JSON logging, CORS, health with DB status; FSD §5 gained E-AUTH-04, E-GEN-02..04) | Next: D-04 | Blocked: — | Demo debt added: —
- 2026-11-09 — Done: D-04 frontend auth (register with 18+/notice checkboxes + metadata, sign in with E-AUTH-01/02/03 mapping, sign out), protected routes, app shell (sidebar → bottom bar < 768 px); verified in a real browser against the Docker GoTrue | Next: D-05 | Blocked: — | Demo debt added: —
- 2026-11-09 — Done: D-05 spike/smoke.py (uv inline deps; AssemblyAI upload→transcribe→delete; Gemini JSON-schema call with analysis-v1.0; prints notes, latency, tokens; --dry-run verified offline) | Next: D-06 | Blocked: real-key run needs the owner's spike/.env | Demo debt added: —
- 2026-11-09 — Done: D-06 POST /api/meetings (multipart audio/TXT/paste; BR-01/02/03/05/07 validation test-first; private storage path; RLS session; segments for text; background scheduling) verified end-to-end with GoTrue token + Storage API | Next: D-07 | Blocked: — | Demo debt added: — (uses DD-01, DD-02, DD-04, DD-05)
