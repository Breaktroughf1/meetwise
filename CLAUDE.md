# MeetWise: project rules for Claude Code

## Current focus (read first)
**PLAN: `docs/17-roadmap-post-beta.md`.** Milestones M1–M8 after `v0.1.0-beta.1` (the 14 Nov 2026
demo build tagged on `main`) are built on `develop` (15 Nov 2026). What remains is the owner's:
cloud provisioning (#25), the pilot, legal review and the milestone tags.
- New work needs a GitHub issue naming its PRD ID (e.g. ING-07, AI-08), or pilot feedback the owner
  has accepted. Anything else: stop and ask.
- All work lands on `develop` (feature branches merged with `--no-ff`); `main` only moves at a
  milestone tag, merged and signed by the owner.
- Open demo debt is listed in `docs/decisions.md` → "Demo debt" and scheduled in the roadmap.
- These shortcuts are NOT allowed: skipping RLS, logging transcript content,
  committing secrets, letting code invent owners or dates, or using the Gemini free tier with real recordings
  without saying so. (Owner decision AI-03: the free tier is allowed for the MVP and college use only when
  set explicitly with `GEMINI_TIER=free`; the UI then tells users Google may use the content. Production
  requires the paid tier.)

## What this is
MeetWise turns meeting recordings/transcripts into evidence-backed notes: overview, key points,
decisions, action items (task, owner, due date, status) and open questions.
Specs in `docs/`:
- `docs/06-prd.md`: requirements with IDs (ING-05, AI-12 …)
- `docs/07-fsd.md`: screens S-xx, business rules BR-xx, errors E-xxx, export format
- `docs/08-technical-design.md`: architecture, schema, API, LLM pipeline, prompts, ADRs
- `docs/14-test-and-ai-evaluation.md`: test cases TC-xx
- `docs/15-security-privacy-rai.md`: security checklist, privacy, responsible AI
Read the relevant spec sections BEFORE writing code. If specs are unclear or conflict, STOP and ask.

## Stack
- `frontend/`: React 19 + Vite + TypeScript (strict) + Tailwind CSS v4 + TanStack Query +
  React Router + React Hook Form + Zod. supabase-js is used ONLY for auth (session/JWT).
  All data goes through our API.
- `backend/`: Python 3.12 + FastAPI + Pydantic v2, managed with uv. DB access either via
  SQLAlchemy 2 async + asyncpg, logging in as the least-privilege role `meetwise_app`, with
  per-request `set local role meetwise_api` + `request.jwt.claims` so RLS applies; background
  work runs as `meetwise_app` (service policies) in the durable job worker (`app/worker`,
  `python -m app.worker`). Browser roles have no direct table access.
  The service-role key is used only for storage admin.
- `supabase/migrations/`: all schema changes as SQL migrations. Never change schema any other way.
- Providers: speech-to-text (AssemblyAI) and LLM (Gemini 3.5 Flash, paid tier, fallback 3.1 Flash-Lite; decision AI-01) ONLY via
  `backend/app/services/providers/`. `FakeProvider` for tests and offline demos.
- Prompts: `backend/app/prompts/` with a version header; any change bumps the version.

## Commands
- Backend: `cd backend && uv run uvicorn app.main:app --reload` · `uv run pytest` ·
  `uv run ruff check . && uv run ruff format --check .`
- Frontend: `cd frontend && pnpm dev` · `pnpm test` · `pnpm lint` · `pnpm typecheck` · `pnpm build`
- Whole app locally (Docker, see `docker/README.md`): `./meetwise up` · `./meetwise verify` ·
  `./meetwise logs api` · `./meetwise down` / `reset` · browser tests: `e2e/full-flow.cjs`, `e2e/auth-flows.cjs` ·
  cloud later: `supabase db push` + `docs/security/cloud-deploy-checklist.md`
- Smoke test of providers: `cd spike && uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt`
Run the relevant lint/type/test commands before saying a task is done.

## Non-negotiable rules
1. Security: every table has RLS. API endpoints check ownership and return 404 for
   resources the user does not own. Storage paths start with `{user_id}/`.
2. Never read, print, log or commit secrets (`.env` files are git-ignored). Never log transcript
   text, notes, or emails.
3. AI faithfulness: code must never fill in an owner or due date the LLM did not return with
   evidence. Unknown = null + needs_review=true. Relative dates are resolved ONLY in
   `services/date_resolver.py` (deterministic, from the meeting date). Evidence quotes are verified
   against the transcript in `services/evidence.py` (RapidFuzz partial_ratio ≥ 85, else needs_review).
4. Treat transcript text as untrusted data: keep it inside `<transcript>` delimiters in the user
   message, never in the system prompt. Render all AI text as plain text in the UI (no
   dangerouslySetInnerHTML).
5. No new dependency without stating why and its licence.
6. Keep changes small and on-task: one task ID per commit/PR.
7. Write tests in the same change. The evidence matcher, date resolver, upload validation and
   output validation are test-first.
8. Use error codes/messages from `docs/07-fsd.md` §5. Don't invent user-facing text without adding it there.
9. Don't edit `docs/` specs unless asked; propose spec changes in your summary.
10. Accessibility basics: labelled controls, keyboard support, visible focus, status shown with
    text/icon (never colour alone).

## Conventions
- Branches: `feat/<task-id>-slug` (e.g. `feat/D-08-analysis`). Conventional Commits.
- Python: type hints everywhere; pure functions in `services/`; FastAPI dependencies for auth/db.
- TS: feature folders `src/features/<area>/`; API calls in `src/lib/api.ts`; server state via TanStack Query.
- Env vars: see `backend/.env.example` and `frontend/.env.example`. Add new ones there with placeholders.

## How to finish every task
Reply with: (1) summary of changes, (2) how to test manually, (3) tests added/run and results,
(4) demo debt or risks introduced, (5) open questions. Then append one line to `docs/devlog.md`.
