# Security audit v2 and full-feature test — 10 Nov 2026

**Scope:** the complete local MVP on `develop` after the owner's request for a production-grade,
fully local build: every API endpoint, the worker, all migrations/RLS/grants, Auth (GoTrue),
Storage, the gateway (Kong), the Docker images and compose stack, the React app, exports, the AI
pipeline, logging/observability, CI. Follows the v1 audit (`2026-11-09-security-audit.md`).

**Result:** 18 findings, all fixed and covered by tests (3 high, 8 medium, 7 low/info). Residual
risks are listed at the end; none blocks the presentation.

## Method

| Area | How it was checked |
| --- | --- |
| Threat model | STRIDE per component (browser, gateway, auth, API, worker, DB, storage, providers); attacker = another signed-in user, an anonymous internet client, a malicious upload, a malicious transcript (prompt injection), a compromised API process |
| Code review | Every router, dependency, service and migration read for authN/authZ, input handling, output encoding, races, error handling, logging |
| Database | Role/grant/policy review; privilege probes as `anon`, `authenticated`, `meetwise_api`, `meetwise_app`; `COPY ... PROGRAM` attempt; `supabase/checks/deploy_checks.sql` (empty = pass) |
| Uploads | Disguised files, zero-byte, oversize, over-duration, zip bomb (60 MB inflating), XXE in DOCX, malformed VTT/SRT |
| AI | Prompt-injection transcript, brace/delimiter injection in title/participants, oversize model output, invented evidence, LLM-computed dates |
| Web | CSP + Trusted Types (zero violations in a full run), headers, CORS (foreign origin refused), clickjacking, session expiry, open redirects, reset-link reuse |
| Containers | Non-root users, read-only root FS, dropped capabilities, no secrets in images, only `127.0.0.1` ports |
| Dependencies | `pip-audit` and `pnpm audit`: no known vulnerabilities; licences of every new dependency recorded |
| Logs | Full end-to-end run, then API logs grepped for names, emails, transcript text: none |
| Functional | 207 backend + 50 frontend tests; `./meetwise verify` (RLS, storage, signup, DB deploy checks, 15 HTTP checks); 27-step browser run of every feature on the production containers; password-reset run with real emails |

## Findings (all fixed)

| ID | Sev. | Finding | Fix |
| --- | --- | --- | --- |
| SA2-01 | **High** | The API connected to Postgres as the **superuser**: an API compromise meant full database control (incl. `COPY ... PROGRAM`, i.e. command execution in the DB container). | Login role `meetwise_app` (no superuser/BYPASSRLS/CREATEROLE/CREATEDB) with exact grants; user requests `SET ROLE meetwise_api` (RLS); background work via explicit service policies. Migration `…0005`. `COPY ... PROGRAM` now refused. |
| SA2-08 | **High** | Account deletion reported success but **left the login in place**: GoTrue enables RLS on `auth.users`, so the delete matched 0 rows. Integration tests missed it because they ran as superuser. | `SECURITY DEFINER` functions `delete_account` / `user_id_by_email` (fixed `search_path`, executable only by `meetwise_app`, migration `…0006`); API refuses to report success unless a row was deleted; **every service session now `SET ROLE meetwise_app`**, so tests exercise production privileges. |
| SA2-12 | **High** (availability) | `httpx` was a dev-only dependency although used at runtime: production installs (`--no-dev`) could not start. | Runtime dependency; CI imports the app with runtime deps only. |
| SA2-09 | Medium | Storage was public through the gateway and owner policies let a user upload **arbitrary, unvalidated files** into their folder (never cleaned up). | Storage removed from the gateway (API reaches it internally); browser-role storage policies dropped (migration `…0004`); account deletion sweeps the whole user folder. |
| SA2-10 | Medium | Local auth had **no brute-force/email-flood limits**; the GoTrue **admin API was reachable** through the gateway; CORS allowed any origin. | Kong: 60/min + 600/h per IP on Auth, `/auth/v1/admin` → 403, CORS locked to the app origin. |
| SA2-11 | Medium | `Settings` repr printed **every secret** (DB password, JWT secret, service key, provider keys) in tracebacks/debug output. | All secrets are `SecretStr`; test asserts none appear in repr/dump. |
| SA2-02 | Medium | Uvicorn's access log wrote **full URLs incl. query strings** (meeting-title searches, owner names). | `--no-access-log`; the app keeps its path-only, allow-listed access log. |
| SA2-03 | Medium | **Race:** concurrent Retry clicks could each pass the "failed" check and process a meeting twice. | Atomic `UPDATE … WHERE status='failed' AND attempts<3 RETURNING`; test with 5 parallel retries → one 202. |
| SA2-13 | Medium | Markdown export rendered **links, images (tracking pixels) and raw HTML** from AI text when opened in a viewer. | All exported text escaped and flattened; tests for images, links, HTML, emphasis. |
| SA2-14 | Medium | **Unlimited concurrent processing** per user (resource exhaustion; BR-06). | Per-user (2) and global (4) processing limits; extra meetings queue. |
| SA2-04 | Low | Unbounded LLM output (overview, lists) could be stored and rendered. | Schema bounds; oversize output goes through the repair retry. |
| SA2-05 | Low | No rate limits on account deletion, profile updates, exports. | 5/h, 30/h, 120/h per user (shared in Postgres). |
| SA2-06 | Low | Unbounded VTT speaker labels. | Capped at 60 characters. |
| SA2-07 | Low | With no provider keys, any upload returned the sample notes **without saying so**. | `/api/health` reports `mode`; the app shows a "Demo mode" notice. |
| SA2-15 | Low | Expired sessions left the user on error screens. | Refresh once and retry, else sign out locally and show E-AUTH-04. |
| SA2-16 | Low | A reused password-reset link still showed the form to an already signed-in user. | Links with an error code are refused; reset revokes all sessions. |
| SA2-17 | Info | JWT issuer not verified. | Fixed issuer in GoTrue, verified by the API. |
| SA2-18 | Info | An auth-service outage was reported as "Email or password is incorrect." | Shown as E-GEN-01. |

## Verified controls

- **Authentication:** GoTrue JWTs verified for signature (HS256 pinned), audience, expiry, issuer, role; anonymous sessions refused; deleted accounts refused immediately (profile check per request); password ≥ 10, reset links 1 h and single-use, refresh-token rotation, all sessions revoked on reset.
- **Authorization:** every table has RLS; browser roles have **no** table, function or storage access; the API's per-request role sees only the caller's rows; every endpoint also filters by owner; unknown and foreign IDs both return 404 (tests for each endpoint); IDOR across meetings blocked.
- **Input:** extension + MIME + signature for audio; server-side duration; transcript parsers with size limits, zip-bomb and XXE protection; body-size limits before parsing; validated query/body models; LIKE wildcards escaped.
- **Output:** React plain-text rendering, ESLint ban on `dangerouslySetInnerHTML`; CSP with Trusted Types; escaped exports; catalogue error messages only (no stack traces).
- **AI:** transcript and all user-entered text only in the user message inside delimiters; schema-constrained, bounded, validated output; evidence verified; dates resolved in code; owners never invented; status not an LLM field.
- **Abuse:** shared rate limits (uploads, retries, account, exports), gateway auth limits, per-user/global processing limits, timeouts on every provider call.
- **Secrets & privacy:** generated per install, `0600`, git-ignored, never in images, never in logs or Sentry (scrubbing tested end to end through the real SDK).
- **Platform:** containers non-root, read-only, no capabilities, `no-new-privileges`; only `127.0.0.1` ports; security headers on API and web (CSP, XFO, nosniff, Referrer-Policy, COOP/CORP, Permissions-Policy, HSTS in production).

## Residual risks (accepted for the presentation)

| # | Risk | Mitigation / plan |
| --- | --- | --- |
| RR-1 | ~~Background processing is in-process (DD-01): a restart drops running jobs.~~ **Resolved 10 Nov (T-08):** durable jobs queue + worker with leases and crash recovery. | — |
| RR-2 | ~~Processing limits are per API instance.~~ **Resolved (T-08):** BR-06 per-user limit is enforced in the queue's claim query (shared by all workers); the global limit is per worker. | — |
| RR-3 | ~~Local stack is plain HTTP on `localhost`, browser talks to three origins.~~ **Resolved 10 Nov:** single origin (web nginx proxies `/api` and `/auth/v1`, CSP `connect-src 'self'`), real client IP forwarded to the auth limiter, opt-in HTTPS (`./meetwise up --https`). | Cloud deploy uses HTTPS + HSTS. |
| RR-4 | ~~Base images pinned by tag, not digest.~~ **Resolved 10 Nov:** all images pinned `tag@sha256`, Dependabot weekly updates. | — |
| RR-5 | ~~No malware scanning of uploads; no MFA; no breached-password check.~~ **Resolved 10 Nov:** TOTP two-step verification (enforced by the API via `current_user_requires_aal2()`, E-AUTH-05); breached-password check (GoTrue HIBP k-anonymity, fails open, E-AUTH-06); optional ClamAV scanning (`./meetwise up --scan`, fails closed, E-UPL-06). | HIBP lookups need outbound internet; scanning is off by default (RAM). |
| RR-6 | Real AssemblyAI/Gemini paths not yet exercised; ZAP not yet run (image unavailable in the build sandbox). | `docs/security/provider-readiness.md`; ZAP job in CI. |
| RR-7 | ~~Supabase session in `localStorage`.~~ **Resolved 10 Nov:** tab-scoped session (`sessionStorage`) unless "Keep me signed in"; 30-min idle sign-out (E-AUTH-07); 15-min access tokens; refresh-token reuse interval 10 s; server session limits 7 days idle / 30 days max. | CSP + Trusted Types + no HTML rendering remain the main XSS defence. |
