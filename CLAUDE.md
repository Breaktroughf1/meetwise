# MeetWise: project rules for Claude Code

## Current focus (read first)
**PLAN: `docs/17-roadmap-post-beta.md`.** Milestones M1–M8 plus the **100% offline air-gapped local AI
engine** (Ollama + Faster-Whisper + `nomic-embed-text`), video uploads, interactive click-to-seek media
playback, GitHub/Linear/Jira task exports, follow-up email drafter, and meeting domain templates are
built on `develop`.
- All work lands on `develop` (feature branches merged with `--no-ff`); `main` only moves at a
  milestone tag, merged and signed by the owner.
- These shortcuts are NOT allowed: skipping RLS, logging transcript content,
  committing secrets, letting code invent owners or dates, or using the Gemini free tier with real recordings
  without saying so. (Owner decision AI-03: the free tier is allowed only when set explicitly with
  `GEMINI_TIER=free`; the UI then tells users Google may use the content. Production requires either
  100% offline local providers or paid cloud tiers.)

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
- Providers: local offline GPU speech-to-text (`FasterWhisperProvider` — `large-v3-turbo`), local LLM (`OllamaProvider` — `qwen2.5:7b-instruct-q4_K_M`), and local embeddings (`OllamaEmbeddingProvider` — `nomic-embed-text`), plus optional cloud providers (AssemblyAI, Gemini 3.5 Flash) ONLY via `backend/app/services/providers/`. `FakeProvider` for automated tests only.
- Prompts: `backend/app/prompts/` with a version header; any change bumps the version.

## Commands
- Backend: `cd backend && uv run uvicorn app.main:app --reload` · `./meetwise test` · `uv run pytest` ·
  `uv run ruff check . && uv run ruff format --check .`
- Frontend: `cd frontend && pnpm dev` · `pnpm test` · `pnpm lint` · `pnpm typecheck` · `pnpm build`
- Whole app locally (Docker, see `docker/README.md`): `./meetwise up` · `./meetwise test` ·
  `./meetwise verify` · `./meetwise check-ai` · `./meetwise logs api` · `./meetwise down` / `reset` ·
  browser tests: `e2e/full-flow.cjs`, `e2e/auth-flows.cjs`, `e2e/test-kit.cjs` (owner test kit), `e2e/a11y.cjs` ·
  cloud later: `supabase db push` + `docs/security/cloud-deploy-checklist.md`
Run the relevant lint/type/test commands before saying a task is done.

## Non-negotiable rules
1. Security: every table has RLS. API endpoints check ownership and return 404 for
   resources the user does not own. Storage paths start with `{user_id}/`.
2. Never read, print, log or commit secrets (`.env` files are git-ignored). Never log transcript
   text, notes, or emails.
3. AI faithfulness: code must never fill in an owner or due date the LLM did not return with
   evidence. Unknown = null + needs_review=true. Relative dates are resolved ONLY in
   `services/date_resolver.py` (deterministic, from the meeting date). Evidence quotes are verified
   against the transcript in `services/evidence.py` (RapidFuzz partial_ratio ≥ 85 and at least 4 words, else needs_review).
   An owner must be a speaker label, a participant or a capitalised name in the transcript.
   `AIRGAPPED=true` is enforced at start-up (no cloud provider, remote Ollama, Resend, external SMTP or Sentry).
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

## Design system (frontend UI)
Reference: `docs/ui-overhaul/README.md`. Direction: "the receipt". A calm document; evidence quotes
hang off a rule that turns dashed when an item needs review.
- **One token source:** `frontend/src/styles/tokens.css`. Colours, type scale, radius, shadow,
  springs, durations and z-layers live there only, with light and dark values and the
  reduced-motion and more-contrast variants. Add a token there before using a new value.
- **Use the semantic utilities.** Write `bg-canvas`, `bg-surface`, `bg-sunken`, `text-text`,
  `text-muted`, `bg-accent`, `text-evidence`, the `success`, `warning` and `danger` pairs,
  `text-caption`, `text-small`, `text-body`, `text-heading`, `text-title`, `text-display`,
  `shadow-1` to `shadow-3`, `rounded-sm`, `rounded-md` and `rounded-lg`, and the
  `ease-spring-*` easings. Never hard-code palette classes (`bg-slate-*`), hex colours, `[Npx]`
  arbitrary values, Tailwind's default `text-xs` to `text-2xl` sizes, or emoji icons.
  `src/design-system.test.ts` fails the build if you do.
- **Primitives:** import from `src/components/ui.tsx` and don't hand-roll a copy. That covers
  Button, IconButton, TextField, SelectField, TextArea, Checkbox, RadioGroup, SegmentedControl,
  Chip, Receipt, Card, SectionHeader, Notice, Dialog (`variant="sheet"` for side and bottom
  sheets), Menu, Toast, EmptyState, Skeleton, Progress, Page, PageHeader and Icon. Also use
  ConfirmDialog, Tabs and badges. Extend a primitive rather than forking it.
- **Icons:** Lucide only, through `<Icon>` (one stroke width). Icon-only buttons use `IconButton`
  with a `label`.
- **Rules:**
  - At most one primary button per view.
  - Every state has an icon or text as well as colour; Chip requires an icon.
  - Targets are at least 44 px; no horizontal scroll at 320 px.
  - Skeletons where the shape is known.
  - Destructive actions use the danger variants plus a ConfirmDialog.
- **Check UI changes:**
  - `pnpm test` (includes the guard) and `node e2e/a11y.cjs` (0 axe violations).
  - The dev gallery: `pnpm dev`, then `/primitives.html?theme=light|dark`.
  - Screenshots at 1440 and 390 px, in light and dark.

## How to finish every task
Reply with: (1) summary of changes, (2) how to test manually, (3) tests added/run and results,
(4) demo debt or risks introduced, (5) open questions. Then append one line to `docs/devlog.md`.
