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
backend/                  FastAPI app (scaffolded in task D-01); prompts in backend/app/prompts/
frontend/                 React app (scaffolded in task D-01)
supabase/migrations/      database schema, RLS and storage policies
fixtures/transcripts/     synthetic/role-play transcripts for tests and the demo
fixtures/audio/           local demo recordings (git-ignored)
eval/                     gold dataset and scoring scripts (after the demo)
spike/                    provider smoke tests
.claude/                  Claude Code settings and slash commands
```

## Getting started (local)

Prerequisites: Node 22 LTS, pnpm, Python 3.12, [uv](https://docs.astral.sh/uv/), Docker Desktop, [Supabase CLI](https://supabase.com/docs/guides/cli), Claude Code.

```bash
git clone https://github.com/Breaktroughf1/meetwise.git && cd meetwise
cp backend/.env.example backend/.env       # fill in keys (never commit .env)
cp frontend/.env.example frontend/.env
supabase init   # first time only (keeps existing supabase/migrations)
supabase start && supabase db reset        # local Postgres + Auth + Storage with migrations
# after task D-01 has scaffolded the apps:
cd backend && uv sync && uv run uvicorn app.main:app --reload
cd frontend && pnpm install && pnpm dev     # http://localhost:5173
```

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
