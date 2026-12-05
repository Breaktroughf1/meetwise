# MeetWise

**AI meeting notes you can trust.** Upload a meeting recording or transcript. MeetWise returns an overview, decisions and action items (owner, due date, status) and open questions. Every item is backed by a quoted line from the transcript. Unknown owners or dates are flagged *Needs review*, never invented.

**Open source and self-hosted.** MeetWise runs on your own machine with local AI, so recordings never leave
it. It is licensed under [AGPL-3.0](LICENSE). Releases are on `main` and listed in [`CHANGELOG.md`](CHANGELOG.md).

**Features:** 100% offline air-gapped local AI (`Ollama` + `Faster-Whisper` + `nomic-embed-text` on GPU,
with optional cloud providers) · upload audio (MP3/WAV/M4A/WebM), video (MP4/WebM/MOV/MKV), or
transcripts (TXT/DOCX/VTT/SRT), paste text, or record in the browser · interactive click-to-seek
audio/video player with karaoke transcript sync and variable playback speed · evidence-backed notes
with long-meeting chunking · domain templates (`General`, `Sprint Planning`, `Sales BANT`, `1-on-1`,
`Executive Brief`) and recurring meeting series · edit notes, tasks, decisions, transcript, and speaker
names · regenerate · export to PDF, Markdown, chat text, GitHub Issues, Linear, and Jira · personalized
follow-up email drafter · read-only share links · My Tasks with daily email reminders · team workspaces
(invitations, shared meetings, assigned tasks) · full-text and semantic search, Ask your meetings ·
Google sign-in · audio retention setting, download my data, account deletion · first-run guide · pricing
waitlist · admin metrics (aggregates only).

## Stack

React 19 + Vite + TypeScript + Tailwind CSS v4 (frontend) · FastAPI + Pydantic v2 (backend) · Supabase Postgres + pgvector with RLS, Auth, and Storage · Local GPU AI via Ollama (`qwen2.5:7b-instruct-q4_K_M`, `nomic-embed-text`) and Faster-Whisper (`large-v3-turbo` on CUDA), with optional AssemblyAI / Google Gemini cloud providers.

## Repository layout

```text
CLAUDE.md                 rules for AI coding agents
docs/                     planning pack (00–16), roadmap (17), decisions, devlog, ADRs
  security/               security audits (v1–v4) and the cloud deploy checklist
backend/                  FastAPI app, worker, prompts (backend/app/prompts/), unit & integration tests
frontend/                 React 19 SPA
docker/                   local Supabase-compatible stack (Postgres/pgvector, Auth, Storage, Kong, Ollama bridge)
supabase/migrations/      database schema, RLS and storage policies
eval/                     gold dataset (scoring in backend/app/evaluation)
test-kit/                 15-file dummy audio, video, transcript & security test kit + TEST-PLAN.md
e2e/                      browser tests (full flow, accessibility, auth flows)
scripts/                  deploy checks (check_deploy.py, set_web_hosts.py)
.claude/                  Claude Code settings and slash commands
```

## Getting started (everything runs locally in Docker)

Requirements:
- **Docker Desktop** (or Docker Engine with Compose v2);
- **Python 3**, for the local secrets and the Ollama container bridge;
- **[Ollama](https://ollama.com)** on the host, for 100% offline inference.

It works on macOS, Linux and Windows (use WSL or Git Bash for `./meetwise`).

Hardware:
- **Minimum:** 16 GB RAM and about 15 GB of free disk. Everything runs on the CPU, and transcription
  and notes are slower.
- **Recommended:** an NVIDIA GPU with 8 GB of VRAM. Run `./meetwise up --gpu`, plus `--diarize` for
  speaker labels; that image needs about 5 GB more disk. See `docker/README.md`.

```bash
git clone https://github.com/Breaktroughf1/meetwise.git && cd meetwise
ollama pull qwen2.5:7b-instruct-q4_K_M
ollama pull nomic-embed-text
./meetwise up        # builds and starts db, auth, storage, gateway, mail, API, worker, web, and Ollama bridge
```

Then open **http://localhost:5173**, create an account, and upload an audio/video recording or transcript.

| Command | What it does |
| --- | --- |
| `./meetwise up` | Build and start everything (first run creates random local secrets in git-ignored `.env` files) |
| `./meetwise up --diarize` | Label speakers in local transcripts (pyannote; on the GPU with `--gpu`, else the CPU; needs a Hugging Face token once). See `docker/README.md` |
| `./meetwise up --gpu` | Transcribe on an NVIDIA GPU (needs the NVIDIA Container Toolkit; remembered, `--no-gpu` turns it off). See `docker/README.md` |
| `./meetwise test` | Run the backend unit test suite inside the API container |
| `./meetwise verify` | Security checks: RLS, storage lockdown, signup rules, DB deploy checks, HTTP headers and CORS |
| `./meetwise check-ai` | Run the production analysis pipeline against the configured LLM and report diagnostics |
| `./meetwise fetch-models` | Download the local speech (and speaker detection) models once while online; then offline |
| `./meetwise check-stt <file>` | Test transcription of an audio/video file with the configured STT provider |
| `./meetwise logs api` | Follow a service's logs (`api`, `worker`, `web`, …) |
| `./meetwise down` / `./meetwise reset` | Stop (keeps data) / stop and delete all local data (keeps the downloaded speech model) |

**AI providers.** Configure in `backend/.env` (see `backend/.env.example`):
- **100% Offline Air-Gapped (recommended):** `AIRGAPPED=true`, `LLM_PROVIDER=ollama`, `STT_PROVIDER=faster-whisper`, `OLLAMA_BASE_URL=http://host.docker.internal:11434`, `OLLAMA_MODEL=qwen2.5:7b-instruct-q4_K_M`, `EMBEDDING_MODEL=nomic-embed-text`.
- **Cloud providers (optional):** `STT_PROVIDER=assemblyai`, `LLM_PROVIDER=gemini`, `ASSEMBLYAI_API_KEY=…`, `GEMINI_API_KEY=…` (`GEMINI_TIER=paid`), then `./meetwise up`.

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

## Contributing

Contributions are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and the
[code of conduct](CODE_OF_CONDUCT.md). Report security problems privately, as described in
[`SECURITY.md`](SECURITY.md). Work happens on `develop`; releases are merged into `main`.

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
| — | [Decision log](docs/decisions.md) · [Devlog](docs/devlog.md) · [Security audits](docs/security/) · [Test Plan](test-kit/TEST-PLAN.md) |
| PDF | **[Complete Compiled Documentation Compendium](docs/MeetWise-Complete-Documentation.pdf)** (all docs combined for teammates & literature review) |

The editable master copy of the planning pack is the Claude doc *MeetWise — Project Initiation & Planning Pack*. The files in `docs/` are a snapshot from 10 Nov 2026; update them when the master changes.

## Privacy

Meeting recordings are sensitive. Get consent from everyone recorded. By default everything runs
locally: Ollama, faster-whisper and optional pyannote, with no audio or text sent out. If you switch on
cloud providers, process real recordings only with paid API tiers that do not train on content. See
[docs/15](docs/15-security-privacy-rai.md).

## Citation

If you use MeetWise in research, please cite it. GitHub's **Cite this repository** button (from
[`CITATION.cff`](CITATION.cff)) gives APA and BibTeX:

> Thaleeparambil, N. R., Biju, A., M P, G., & BreaktroughF1 LLP (2026). *MeetWise: offline,
> evidence-backed meeting notes* (Version 1.4.2) [Computer software]. Zenodo.
> https://doi.org/10.5281/zenodo.24766534

The Zenodo record archives the exact v1.4.2 source, including the evaluation data.

A research paper on MeetWise by its developers is in drafting and has not been submitted yet. Its
evaluation (scripts, results draft and human judgements) is in [`eval/`](eval/).

## Licence

Copyright (C) 2026 [BreaktroughF1 LLP](https://github.com/Breaktroughf1) and the MeetWise contributors
([`CONTRIBUTORS.md`](CONTRIBUTORS.md)).

MeetWise is free software: you can redistribute it and/or modify it under the terms of the
**GNU Affero General Public License, version 3 only** ([`LICENSE`](LICENSE)). It is distributed
WITHOUT ANY WARRANTY.

If you run a modified version as a network service, you must offer its users the source of that
version. The app shows a "Source code" link for this; set `VITE_SOURCE_URL` in `frontend/.env` to
point at your fork.

Third-party components and AI models keep their own licences: see
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
