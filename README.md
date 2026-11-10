# MeetWise

**AI meeting notes you can trust.** Upload a meeting recording or transcript. MeetWise returns an overview, decisions and action items (owner, due date, status) and open questions. Every item is backed by a quoted line from the transcript. Unknown owners or dates are flagged *Needs review*, never invented.

> Status: **MVP demo sprint**, with the demo on **14 Nov 2026**. See [`docs/demo/00-mvp-demo-plan.md`](docs/demo/00-mvp-demo-plan.md).

## Stack

React + Vite + TypeScript + Tailwind (frontend) · FastAPI + Pydantic (backend) · Supabase Postgres with RLS, Auth and Storage · AssemblyAI (speech-to-text) · Google Gemini 2.5 Flash, paid tier (LLM).

## Repository layout

```text
CLAUDE.md                 rules for Claude Code (read this first if you are an AI agent)
docs/                     project initiation & planning pack (01–16) + demo plan + ADRs
  demo/                   ACTIVE: 4-day MVP demo plan, demo script
backend/                  FastAPI app; prompts in backend/app/prompts/
frontend/                 React app
docker/                   local Supabase-compatible stack (Postgres, Auth, Storage)
supabase/migrations/      database schema, RLS and storage policies
fixtures/transcripts/     synthetic/role-play transcripts for tests and the demo
fixtures/audio/           local demo recordings (git-ignored)
eval/                     gold dataset and scoring scripts (after the demo)
spike/                    provider smoke tests
.claude/                  Claude Code settings and slash commands
```

## Getting started (local)

Prerequisites: Node 22 LTS, pnpm, Python 3.12, [uv](https://docs.astral.sh/uv/), Docker, Claude Code.
Local development runs a Supabase-compatible stack in Docker (Postgres + Auth + Storage); see
[`docker/README.md`](docker/README.md). A real Supabase project is only needed for deployment.

```bash
git clone https://github.com/Breaktroughf1/meetwise.git && cd meetwise
python3 docker/gen_env.py                         # local secrets -> docker/.env, backend/.env, frontend/.env
docker compose -f docker/docker-compose.yml up -d # Postgres + Auth + Storage + migrations
docker/scripts/verify.sh                          # RLS and signup checks
cd backend && uv sync && uv run uvicorn app.main:app --reload    # http://localhost:8000/docs
cd frontend && pnpm install && pnpm dev                          # http://localhost:5173
```

`backend/.env` starts with `STT_PROVIDER=fake` and `LLM_PROVIDER=fake` (offline demo notes).
Put real AssemblyAI and paid-tier Gemini keys there and switch both to the real providers when ready.

Checks: `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest`
(integration tests need the Docker stack) · `cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build`.

## Deploying (demo task D-14, timebox 2 h)

1. **Supabase project:** `supabase link --project-ref <ref> && supabase db push` (or run
   `supabase/migrations/*.sql` in the SQL editor). Auth → turn off "Confirm email" for the demo (DD-06),
   set the minimum password length to 10 (FSD S-01), and keep anonymous sign-ins disabled.
   **Before any external user (pilot):** turn "Confirm email" on, configure SMTP, and add the
   Vercel URL to the redirect allow list; the app already handles the check-inbox, E-AUTH-02 and
   Resend-link flow (tested locally, see `docker/README.md`).
   Check the `meeting-audio` bucket exists and is private.
2. **API on Render:** New → Blueprint → this repo (uses [`render.yaml`](render.yaml)). Fill the
   `sync: false` variables (Supabase URL/keys/JWT secret, pooled `DATABASE_URL`, AssemblyAI key,
   paid-tier Gemini key, `FRONTEND_ORIGIN`). Check `https://<api>.onrender.com/api/health` says
   `"database": "ok"`. The free instance sleeps: open the health URL 5 minutes before the demo.
3. **Frontend on Vercel:** import the repo with root directory `frontend/` (uses
   [`frontend/vercel.json`](frontend/vercel.json)); set `VITE_API_BASE_URL` (Render URL),
   `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`. Then set the Vercel URL as `FRONTEND_ORIGIN` on Render.
   If the API is not on `*.onrender.com`, add its host to `connect-src` in the CSP in `frontend/vercel.json`.
4. In Supabase Auth → URL configuration, add the Vercel URL as Site URL.

Full list and automated post-deploy checks: [`docs/security/cloud-deploy-checklist.md`](docs/security/cloud-deploy-checklist.md).

If any step fails inside the timebox, demo on localhost (demo plan §3, D-14).

**Backup meeting (D-15):** sign up in the app, then
`cd backend && uv run python -m scripts.seed_demo --email <your-email> --date 2026-11-14`
pre-processes the demo transcript into that account with the providers in `backend/.env`.

## Developing with Claude Code

1. Open the repo in Claude Code. It reads `CLAUDE.md` automatically.
2. Pick the next task from the demo plan (D-01 … D-15) or GitHub Issues.
3. Run `/task D-01` (slash command in `.claude/commands/task.md`). Claude Code reads the specs, proposes a plan, waits for your OK, then implements with tests.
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

The editable master copy of the planning pack is the Claude doc *MeetWise — Project Initiation & Planning Pack*. The files in `docs/` are a snapshot from 10 Nov 2026; update them when the master changes.

## Privacy

Meeting recordings are sensitive. Get consent from everyone recorded. Real recordings must only be processed with paid API tiers that do not train on content. See [docs/15](docs/15-security-privacy-rai.md).
