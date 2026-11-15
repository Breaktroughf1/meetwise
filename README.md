# MeetWise

**AI meeting notes you can trust.** Upload a meeting recording or transcript. MeetWise returns an overview, decisions and action items (owner, due date, status) and open questions. Every item is backed by a quoted line from the transcript. Unknown owners or dates are flagged *Needs review*, never invented.

> Status: `v0.1.0-beta.1` (14 Nov 2026 demo build) is on `main`. Milestones M1–M8 of the
> [post-beta roadmap](docs/17-roadmap-post-beta.md) are built on `develop` and wait for the cloud
> deployment, the pilot and the owner's milestone tags. Changes: [`CHANGELOG.md`](CHANGELOG.md).

**Features:** upload a recording or transcript, paste text or record in the browser · evidence-backed
notes with long-meeting support · edit notes, tasks, decisions, transcript and speaker names ·
regenerate · export to PDF, Markdown or chat text · read-only share links · My Tasks with daily email
reminders · team workspaces (invitations, shared meetings, assigned tasks) · full-text and semantic
search, Ask your meetings · Google sign-in · audio retention setting, download my data, account
deletion · first-run guide and sample meeting · pricing waitlist · admin metrics (aggregates only).

## Stack

React + Vite + TypeScript + Tailwind (frontend) · FastAPI + Pydantic (backend) · Supabase Postgres with RLS, Auth and Storage · AssemblyAI (speech-to-text) · Google Gemini 3.5 Flash, paid tier, with an automatic fallback model (LLM).

## Repository layout

```text
CLAUDE.md                 rules for Claude Code (read this first if you are an AI agent)
docs/                     planning pack (01–16), roadmap (17), decisions, devlog, ADRs
  demo/                   MVP demo plan and demo guide (14 Nov 2026)
  security/               security audits (v1–v4) and the cloud deploy checklist
backend/                  FastAPI app; prompts in backend/app/prompts/
frontend/                 React app
docker/                   local Supabase-compatible stack (Postgres, Auth, Storage)
supabase/migrations/      database schema, RLS and storage policies
fixtures/transcripts/     synthetic/role-play transcripts for tests and the demo
fixtures/audio/           local demo recordings (git-ignored)
eval/                     gold dataset (scoring in backend/app/evaluation)
spike/                    provider smoke tests
e2e/                      browser tests (full flow, accessibility, auth flows)
scripts/                  deploy checks (check_deploy.py, set_web_hosts.py)
.claude/                  Claude Code settings and slash commands
```

## Getting started (everything runs locally in Docker)

Requirements: **Docker Desktop** (or Docker Engine with Compose v2) and **Python 3** (only to
generate local secrets). Works on macOS, Linux and Windows (use WSL or Git Bash for `./meetwise`).

```bash
git clone https://github.com/Breaktroughf1/meetwise.git && cd meetwise
git checkout develop
./meetwise up        # builds and starts db, auth, storage, gateway, mail, API and web
```

Then open **http://localhost:5173**, create an account and upload a meeting
(`fixtures/transcripts/demo-sprint-planning.txt` works out of the box).

| Command | What it does |
| --- | --- |
| `./meetwise up` | Build and start everything (first run creates random local secrets in git-ignored `.env` files) |
| `./meetwise verify` | Security checks: RLS, storage lockdown, signup rules, DB deploy checks, HTTP headers and CORS |
| `./meetwise seed you@example.com` | Add the processed demo meeting to an existing account (backup for the presentation) |
| `./meetwise logs api` | Follow a service's logs (`api`, `worker`, `web`, …) |
| `./meetwise down` / `./meetwise reset` | Stop (keeps data) / stop and delete all local data |

**AI providers.** By default the app uses offline fake providers (realistic demo notes, no keys
needed). For real transcription and notes, edit `backend/.env`: `STT_PROVIDER=assemblyai`,
`LLM_PROVIDER=gemini`, `ASSEMBLYAI_API_KEY=…`, `GEMINI_API_KEY=…` (paid tier), then `./meetwise up`.

**Emails** (password reset, optional sign-up confirmation) are caught locally at http://127.0.0.1:54324.

All ports are bound to `127.0.0.1`. Auth, storage and the database use the open-source Supabase
components, so moving to a hosted Supabase project later is a configuration change
(see `docs/security/cloud-deploy-checklist.md`).

### Developing without containers

```bash
./meetwise up && docker compose -f docker/docker-compose.yml stop api web
cd backend && uv sync && uv run uvicorn app.main:app --reload    # http://localhost:8000/docs
cd frontend && pnpm install && pnpm dev                          # http://localhost:5173
```

Checks: `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest`
(integration tests need the stack) · `cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build`
· full browser flow: see `e2e/full-flow.cjs`.

## Deploying to the cloud (later)

1. **Supabase project:** `supabase link --project-ref <ref> && supabase db push` (or run
   `supabase/migrations/*.sql` in the SQL editor). Auth: keep "Confirm email" on (DD-06) with Resend
   as custom SMTP and the templates in `supabase/templates/`, set the minimum password length to 10
   (FSD S-01), keep anonymous sign-ins disabled, and add the Vercel URL to the redirect allow list.
   Google sign-in (AUTH-06) needs a Google OAuth client.
   Check the `meeting-audio` bucket exists and is private.
2. **API on Render:** New → Blueprint → this repo (uses [`render.yaml`](render.yaml)). Fill the
   `sync: false` variables (Supabase URL/keys/JWT secret, pooled `DATABASE_URL`, AssemblyAI key,
   paid-tier Gemini key, `FRONTEND_ORIGIN`, `ANALYTICS_SALT`, `LINK_SECRET`, `RESEND_API_KEY`,
   `EMAIL_FROM`, `ADMIN_USER_IDS`). Check `https://<api>.onrender.com/api/health` says
   `"database": "ok"`, then set the repository variable `HEALTH_URL` to turn on the uptime check.
3. **Frontend on Vercel:** import the repo with root directory `frontend/` (uses
   [`frontend/vercel.json`](frontend/vercel.json)); set `VITE_API_BASE_URL` (Render URL),
   `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`. Then set the Vercel URL as `FRONTEND_ORIGIN` on Render.
   If the API is not on `*.onrender.com`, add its host to `connect-src` in the CSP in `frontend/vercel.json`.
4. In Supabase Auth → URL configuration, add the Vercel URL as Site URL.

Full list and automated post-deploy checks: [`docs/security/cloud-deploy-checklist.md`](docs/security/cloud-deploy-checklist.md).

**Backup meeting (D-15):** sign up in the app, then
`cd backend && uv run python -m scripts.seed_demo --email <your-email> --date 2026-11-14`
pre-processes the demo transcript into that account with the providers in `backend/.env`.

## Developing with Claude Code

1. Open the repo in Claude Code. It reads `CLAUDE.md` automatically.
2. Pick the next task from the roadmap or GitHub Issues (each names its PRD ID).
3. Run `/task <ID>` (slash command in `.claude/commands/task.md`). Claude Code reads the specs, proposes a plan, waits for your OK, then implements with tests.
4. Review the diff with `/review`, then commit. Log progress in `docs/devlog.md`.

## Documentation

| # | Document |
| --- | --- |
| 00 | [Overview & index](docs/00-overview.md) |
| 01 | [Business case & feasibility](docs/01-business-case.md) |
| 02 | [Project charter](docs/02-project-charter.md) |
| 03 | [Stakeholder register](docs/03-stakeholder-register.md) |
| 04 | [Market requirements (MRD)](docs/04-mrd.md) |
| 05 | [Product vision & strategy](docs/05-product-vision-strategy.md) |
| 06 | [Product requirements (PRD)](docs/06-prd.md) |
| 07 | [Functional specification (FSD)](docs/07-fsd.md) |
| 08 | [Technical design](docs/08-technical-design.md) |
| 09 | [Scope statement & WBS](docs/09-scope-statement-wbs.md) |
| 10 | [Statement of work](docs/10-sow.md) |
| 11 | [Project management plan](docs/11-project-management-plan.md) |
| 12 | [Risk register](docs/12-risk-register.md) |
| 13 | [Quality management plan](docs/13-quality-management-plan.md) |
| 14 | [Test & AI evaluation plan](docs/14-test-and-ai-evaluation.md) |
| 15 | [Security, privacy & responsible AI](docs/15-security-privacy-rai.md) |
| 16 | [Claude Code kickoff](docs/16-claude-code-kickoff.md) |
| 17 | [Roadmap after the beta (M1–M8)](docs/17-roadmap-post-beta.md) |
| — | [Decision log](docs/decisions.md) · [Devlog](docs/devlog.md) · [Security audits](docs/security/) |

The editable master copy of the planning pack is the Claude doc *MeetWise — Project Initiation & Planning Pack*. The files in `docs/` are a snapshot from 10 Nov 2026; update them when the master changes.

## Privacy

Meeting recordings are sensitive. Get consent from everyone recorded. Real recordings must only be processed with paid API tiers that do not train on content. See [docs/15](docs/15-security-privacy-rai.md).
