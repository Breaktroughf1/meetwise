# Security audit and full-feature test — 9 Nov 2026

Scope: everything on `develop` after merging D-01…D-15 (backend API and worker, frontend, database
migrations and RLS, local Docker stack, deploy config, CI). Checked against CLAUDE.md non-negotiable
rules and the release-gate checklist in `docs/15-security-privacy-rai.md` §3.

## Method

| Area | How |
| --- | --- |
| Dependencies | `pip-audit` on locked runtime deps; `pnpm audit` |
| Secrets | Regex scan of every tracked file and the full git history; `.env` ignore check; gitleaks already runs in CI |
| Authorization | Code review of every endpoint; integration tests as two users; SQL proof-of-concept against RLS acting as a client of Supabase's REST API |
| Input handling | Upload validation, body size, form limits, path handling, SQL (ORM + bound parameters) |
| AI safety | Prompt construction (transcript only in the user message, delimiters), output validation, plain-text rendering |
| Web | CORS, security headers, CSP, API docs exposure, token handling |
| Logging | Allow-listed log fields; a full end-to-end run was grepped for names, emails and transcript text (0 hits) |
| Availability | Rate limits, timeouts, lost background tasks |
| Live probes | Oversized upload, missing/forged token, foreign ID, malformed ID, response headers |
| Functional | 167 backend tests, 30 frontend tests, `docker/scripts/verify.sh`, and a 19-step browser run of every feature on the production build with the strict CSP (`e2e/full-flow.cjs`) |

## Findings

| ID | Severity | Finding | Fix | Status |
| --- | --- | --- | --- | --- |
| SA-01 | **High** | Users can update their own `meetings` rows directly through Supabase's REST API (RLS permits owner writes). Pointing `file_path` at another user's object made the service-role worker transcribe it into the attacker's meeting, and Delete would remove it (cross-tenant read/delete). Proven with a SQL PoC. | Migration `20261110000001` adds a CHECK constraint (`file_path` must start with `{user_id}/{meeting_id}/`); worker and delete endpoint also verify the prefix (`services/storage.owned_path`). | Fixed, tested |
| SA-02 | Medium | No request body limit: huge or endless uploads were parsed/spooled before validation (disk/memory DoS). | ASGI middleware: upload limit + 1 MB on `POST /api/meetings`, 256 KB elsewhere, counts streamed bytes; 413. | Fixed, tested |
| SA-03 | Medium | No rate limits on cost-bearing endpoints (provider spend abuse). | Per-user sliding window: 20 uploads/h, 10 retries/h; 429 `E-GEN-05` + `Retry-After` (added to FSD §5). | Fixed, tested |
| SA-04 | Low | API explorer (`/docs`, `/openapi.json`) public in production; API lacked CSP / frame / cache headers. | Docs off in production; `CSP: default-src 'none'`, `X-Frame-Options: DENY`, `Cache-Control: no-store`, HSTS in production. | Fixed, tested |
| SA-05 | Low | Production accepted `*` or `http://` CORS origins and an `http://` Supabase URL. | Start-up refuses them. | Fixed, tested |
| SA-06 | Low | Anonymous Supabase sessions (role `authenticated`) would be accepted if anonymous sign-ins were enabled. | Tokens with `is_anonymous: true` get 401. | Fixed, tested |
| SA-07 | Medium (availability) | With BackgroundTasks (DD-01), a restart or sleeping instance left meetings stuck in a running state with no Retry. | Start-up and status polling mark meetings running > 30 min as failed (`E-STT-02` / `E-AI-01`) so Retry works. | Fixed, tested |
| SA-08 | Low | `minimatch` DoS advisory (GHSA-g3hv-75wg-m249), dev-only via ESLint. | pnpm override `^11.0.1`; audits now clean; CI `dependency-audit` job added. | Fixed |
| SA-09 | Low | Startup config errors echoed every setting value (secrets) into logs. | `ConfigError` lists problems only (found during D-14). | Fixed, tested |
| SA-10 | Low | Frontend had no CSP. | `frontend/vercel.json`: strict CSP (self + Supabase + Render API, no inline script/style), Permissions-Policy. Verified in the browser run with zero CSP violations. | Fixed |
| SA-11 | Info | `.env` files created world-readable by `docker/gen_env.py`. | Written with mode 0600. | Fixed |
| CI-01 | Info | Frontend CI job could not resolve the pnpm version (no root `package.json`). | `package_json_file: frontend/package.json`. | Fixed |
| UI-01 | Low (a11y) | Meeting page scrolled horizontally at 360 px (TC-32) because an absolutely positioned screen-reader label escaped the table scroller. | Scroller is `position: relative`. | Fixed, tested in browser |

## Verified controls (no change needed)

- RLS enabled on every table; owner policies; `jobs` and `deletion_log` have no client policies (`verify.sh`).
- API runs each request as `authenticated` with the caller's claims (also after explicit commits), plus a `user_id` filter; unknown and foreign IDs both return 404.
- JWT: algorithm pinned per mode, audience `authenticated`, `exp`/`sub` required; `alg: none` rejected (live probe).
- Uploads: extension + MIME + signature must agree; zero-byte / disguised files rejected; storage names are random UUIDs under the owner's folder; private bucket.
- No SQL string building in app code; malformed IDs are rejected by validation (422).
- Transcript text only in the user message inside `<transcript>`; delimiter tags in transcript text are defanged; JSON-schema output validated; code never invents owners or dates; status is not an LLM field.
- All AI text rendered as plain text; ESLint bans `dangerouslySetInnerHTML`.
- Logs: allow-listed metadata only; no transcript text, notes, emails or tokens (verified by grep after a full run).
- No secrets in the repository or its history; `.env` files ignored.

## Residual risks and follow-ups (not blocking the demo)

| # | Risk | Recommendation | When |
| --- | --- | --- | --- |
| R-1 | Rate limiter is in-memory, per instance. | Fine for one Render instance; move to Postgres/Redis before scaling out. | Before >1 instance |
| R-2 | BackgroundTasks are not durable (DD-01); SA-07 only makes failures recoverable. | Jobs table + worker (ADR-006). | Sprint 1 |
| R-3 | Owners can still change their own rows directly through Supabase's REST API (e.g. status, attempts). Self-only impact. | Give the API its own DB role and revoke direct table writes from `authenticated`, or add column-level grants. | Sprint 1 |
| R-4 | Email confirmation off (DD-06). | Turn on before any external user. | Before pilot |
| R-5 | Supabase session in `localStorage` (XSS would expose it). | Mitigated by CSP and plain-text rendering; keep both. | Ongoing |
| R-6 | Participant names (entered by the uploader) appear in the system prompt. | Only affects the uploader's own notes; consider moving them to the user message. | Sprint 2 |
| R-7 | Real AssemblyAI/Gemini paths and provider retention not yet exercised. | Run `spike/smoke.py`; record provider retention settings (docs/15 §1). | Before demo |
| R-8 | No OWASP ZAP scan, no Sentry (CUT for the demo). | Run ZAP baseline on the deployed build; add Sentry with scrubbing. | Sprint 1 |
| R-9 | Cloud Supabase settings are manual (password length 10, anonymous sign-ins off, backups). | Follow README deploy steps; enable backups for the pilot. | At deploy |

## Follow-up status (10 Nov 2026)

| # | Status | What was done |
| --- | --- | --- |
| R-1 | Done | Rate limits stored in Postgres (`take_rate_limit`, atomic per key); correct across instances and restarts |
| R-2 | Deferred (owner decision) | Jobs table + worker stays the first task of Sprint 1; SA-07 recovery covers lost tasks until then |
| R-3 | Done | API uses its own `meetwise_api` role; `anon`/`authenticated` have no direct table access |
| R-4 | Done (kept off) | Confirmation switchable in the Docker stack (Mailpit), Resend link on E-AUTH-02, tested on, left off for the demo |
| R-5 | Done | CSP now enforces Trusted Types; zod runs jitless; zero violations in the full browser run |
| R-6 | Done | Prompt `analysis-v1.1`: title and participants moved to the user message; brace/delimiter injection inert |
| R-7 | Partly done | Gemini provider contract tests with real SDK types; live runs need the owner's keys (`provider-readiness.md`) |
| R-8 | Done / pending CI | Sentry with strict scrubbing (off without DSN); ZAP baseline + API scan in CI (image unavailable in the dev container); headers ZAP would flag fixed |
| R-9 | Done (checks) | `cloud-deploy-checklist.md`, `supabase/checks/deploy_checks.sql`, `scripts/check_deploy.py` |

See the follow-up audit: [`2026-11-10-security-audit-v2.md`](2026-11-10-security-audit-v2.md).
