# 08 · Technical Design & Architecture (SAD)

> Updated **22 Nov 2026** with the complete as-built architecture (§10), including M1–M8, the 100% offline air-gapped local AI engine (`Ollama` + `Faster-Whisper` + `nomic-embed-text`), video meeting uploads, HTTP 206 media streaming, task exports, follow-up email drafter, and domain templates.

MeetWise is a React 19 single-page app talking to a FastAPI backend. Supabase (open-source local Docker stack or hosted cloud) supplies Postgres 16 + `pgvector` (with Row Level Security), GoTrue authentication, and private file storage. Media uploads (`MP3`, `WAV`, `M4A`, `WebM`, `MP4`, `MOV`, `MKV`) go via signed direct-to-storage URLs and are validated server-side for magic bytes and container duration. A durable Postgres-backed async job worker drives speech-to-text transcription, Pydantic-validated structured LLM extraction, and 768-dim vector embeddings — running either **100% offline on a local GPU** (`Ollama` + `Faster-Whisper`, zero data egress) or via optional cloud APIs (`AssemblyAI` + `Gemini`).

## 1. Architecture overview

```mermaid
flowchart LR
    subgraph Client
      W["Web app<br/>React SPA on Vercel"]
    end
    subgraph Backend["Backend on Render"]
      API["FastAPI API<br/>auth checks, CRUD, exports,<br/>validates files, creates jobs"]
      WK["Job worker<br/>transcribe, analyse, validate,<br/>retention, reminders"]
    end
    subgraph Supabase
      ST[("Storage<br/>private bucket")]
      PG[("Postgres + RLS<br/>meetings, notes, tasks, jobs")]
      AU["Auth<br/>issues JWTs"]
    end
    STT["AssemblyAI<br/>speech-to-text"]
    LLM["Gemini 3.5 Flash (+ fallback)<br/>notes as JSON"]

    W -- "sign in, receive JWT" --> AU
    W -- "REST + JWT" --> API
    W -- "direct audio upload (signed URL)" --> ST
    API -- "SQL as the user (RLS)" --> PG
    WK --> PG
    WK -- "signed audio URL" --> STT
    STT -. "fetches audio" .-> ST
    WK -- "transcript" --> LLM
```

The browser never calls an AI provider. AssemblyAI fetches the audio itself through a short-lived signed URL. Every API query runs as the signed-in user, so Postgres RLS applies.

| Component | Technology | Responsibility | Hosting |
| --- | --- | --- | --- |
| Web client | React 19, Vite, TypeScript, Tailwind CSS v4, TanStack Query, React Router, React Hook Form + Zod, supabase-js (auth only) | UI, client checks, upload, status polling | Vercel (Hobby during the academic phase; Pro before any commercial use) |
| API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + asyncpg, httpx | Auth checks, meeting CRUD, upload validation, job creation, exports | Render web service (free during dev; Starter for the pilot) |
| Job runner | Same codebase; asyncio worker loop on the durable `jobs` table (T-08): separate `worker` container locally, in-process on a single Render service, separate Render worker in R2 | Transcription, analysis, retention, reminders | Render |
| Database | Supabase Postgres 15+ with RLS; pgvector in R2 | System of record | Supabase (free → Pro for the pilot) |
| Auth | Supabase Auth (email/password; Google in R2) | Identity, JWT issuing | Supabase |
| File storage | Supabase Storage, private bucket `meeting-audio` | Audio and transcript files | Supabase |
| Speech-to-text | `FasterWhisperProvider` (`large-v3-turbo` on CUDA, offline; optional local speaker detection with `PyannoteDiarizer`, labels Speaker 1, 2…) or `AssemblyAIProvider` (cloud, labels Speaker A, B…) via `TranscriptionProvider` | Transcript, timestamps, speaker labels | Local GPU / External API |
| LLM | `OllamaProvider` (`qwen2.5:7b-instruct-q4_K_M`, 16k ctx, JSON schema, offline) or `GeminiProvider` (cloud) via `LLMProvider` | Summary, extraction, repair, templates | Local GPU / External API |
| Embeddings | `OllamaEmbeddingProvider` (`nomic-embed-text`, 768d, offline) or `GeminiEmbeddingProvider` (`gemini-embedding-001`, 768d) | Semantic search & cross-meeting Ask AI | Local GPU / External API |
| Monitoring | Sentry (frontend + backend), structured logs | Errors, performance | SaaS free tier |

## 2. Key flows

**Audio upload and processing (target design)**

1. `POST /api/meetings` (title, date, participants, source_type=audio, file name, size, consent=true) → creates the meeting (`status=draft`) and returns a **signed upload URL** valid for 15 minutes for `meeting-audio/{user_id}/{meeting_id}/{uuid}.{ext}`.
2. The browser uploads the file straight to Supabase Storage with progress events.
3. `POST /api/meetings/{id}/process` → the API reads the first 64 KB to check the file signature, runs `ffprobe` on a short-lived signed URL to read duration and codec, enforces BR-01/02, sets `status=uploaded` and inserts a `jobs` row (`type=transcribe`).
4. The worker claims the job (`SELECT … FOR UPDATE SKIP LOCKED`) and sets `transcribing`. It creates a 1-hour signed URL, submits it to AssemblyAI with speaker labels on and participant names as word hints, then polls every 5 s (timeout 20 min).
5. The worker saves `transcript_segments` and duration, sets `analyzing`, and enqueues `type=analyze`.
6. The analysis pipeline (section 5) runs, then validated results are written in one transaction, then `completed`.
7. The client polls `GET /api/meetings/{id}/status` every 3 s and fetches the full meeting on completion.

**Demo flow (14 Nov):** `POST /api/meetings` is multipart (fields + file or pasted text). The API validates (extension + MIME + magic bytes, size), uploads to storage with the service role at `{user_id}/{meeting_id}/{uuid}.{ext}`, sets `uploaded`, and schedules `process_meeting(meeting_id)` via FastAPI `BackgroundTasks`. That function runs transcribe → analyze and updates `meetings.status`. Duration is read from the file's own headers at upload with `tinytag` (pure Python, no subprocess) and rejected over the limit (E-UPL-03); AssemblyAI's duration is a second check.

**Transcript upload:** small files (≤ 2 MB) go through `POST /api/meetings` as multipart. The API extracts text (python-docx for DOCX with a zip-bomb pre-check and entity resolution off; an in-house VTT/SRT cue parser that keeps start/end times; UTF-8 for TXT) into segments, sets `uploaded`, and enqueues `analyze` directly. Plain text without timestamps is split into segments by line (one segment per non-empty line; speaker taken from a leading `Name:` if present).

## 3. Data model

The full SQL lives in `supabase/migrations/20261110000000_init_schema.sql` (types, tables, indexes, `updated_at` triggers, the profile-on-signup trigger, RLS policies, private storage bucket and storage policies).

Tables: `profiles` (1:1 with `auth.users`; 18+ confirmation and notice version required), `meetings`, `transcript_segments`, `analyses` (current analysis per meeting with provider/model/prompt version/tokens/cost), `decisions`, `action_items`, `jobs` (used after the demo), `deletion_log` (audit, no content).

Relationships: profiles 1–n meetings; meetings 1–n transcript_segments, analyses, decisions, action_items, jobs. All child rows cascade on meeting delete.

**R2 & Post-M8 additions:** `workspaces`, `workspace_members(role)`, `share_links(token_hash, expires_at, revoked_at)`, `segment_embeddings(vector(768))` with `pgvector`, `feedback`, `usage_monthly`, `analytics_events`, `waitlist_entries`, `'video'` source type enum (migration `0019`), and `meetings.template_type` / `meetings.series_id` (migration `0020`). RLS policies enforce "owner OR workspace member".

**How the API respects RLS.** The API checks the Supabase JWT (HS256 secret or JWKS, audience `authenticated`, expiry, issuer). It logs in to Postgres as **`meetwise_app`** (no superuser, no BYPASSRLS). For each user request it opens a transaction that runs `set local role meetwise_api` (a member of `authenticated`, so the owner policies apply) and `select set_config('request.jwt.claims', '<claims json>', true)`, so Postgres RLS applies to every query; it also checks that the caller's profile still exists. App-level `user_id` filters are a second layer. Background processing runs as `meetwise_app` through explicit service policies and always works from a specific `meeting_id`; account deletion and the email lookup go through two `SECURITY DEFINER` functions. The browser roles `anon` and `authenticated` have **no** direct table, function or storage access (supabase-js is used for auth only). Migrations `…0002` to `…0006`.

## 4. API contract (all under `/api`, JSON, Bearer JWT except where noted)

| Method | Path | Purpose | PRD | Demo |
| --- | --- | --- | --- | --- |
| GET | `/health` | Public health and version | OPS-04 | ✔ |
| POST | `/meetings` | Create meeting; JSON for audio (returns signed upload URL) or multipart for a transcript. **Demo: multipart for everything** | ING-01..06 | ✔ |
| POST | `/meetings/{id}/process` | Validate the stored file and enqueue processing | ING-05, STT-01 | — |
| GET | `/meetings?q=&from=&to=&content=` | List or search own meetings; `content=true` = Postgres full-text search with `ts_headline` snippet (hits marked ⟦ ⟧) | HIS-01..03 | ✔ title + dates; M3 full text |
| GET | `/meetings/{id}` | Meeting, current analysis, decisions, action items | REV-01 | ✔ |
| GET | `/meetings/{id}/status` | `{status, stage, error_code, progress}` | OPS-01 | ✔ |
| GET | `/meetings/{id}/transcript` | Segments (with original text if edited) | STT-02, REV-05 | ✔ |
| PATCH | `/meetings/{id}` | Title, speaker_names (labels must exist in the transcript; empty name removes) | ING-01, STT-04 | M3 (title, speaker names) |
| PATCH | `/meetings/{id}/analysis` | Overview, key points, open questions; marks `edited_sections` (kept on regenerate) | REV-02 | M2 |
| PATCH | `/meetings/{id}/transcript` | Edit segments (original kept; evidence of unconfirmed AI items re-checked); completed meetings only | REV-05 | M2 |
| POST | `/meetings/{id}/retry` | Retry the failed stage | OPS-01 | ✔ |
| POST | `/meetings/{id}/regenerate` | Re-run analysis (BR-14); completed meetings only, 10/h | AI-11 | M2 |
| DELETE | `/meetings/{id}` | Delete meeting and files | HIS-04 | ✔ |
| POST / PATCH / DELETE | `/meetings/{id}/decisions[/{did}]` | Create, edit, confirm, delete decisions | REV-02, REV-04 | ✔ (PATCH confirm); M2 create/edit/delete |
| POST / PATCH / DELETE | `/meetings/{id}/action-items[/{aid}]` | Create, edit, confirm, delete tasks | REV-03, REV-04, TSK-01 | ✔ |
| GET | `/action-items?status=&due=&owner=` | My Tasks | TSK-02 | ✔ |
| GET | `/meetings/{id}/export?format=pdf\|md\|chat` | Export (PDF: ReportLab, server-side; chat: plain text) | EXP-01..03 | ✔ md; M2 pdf + chat |
| GET | `/dashboard` | Stat cards and recent meetings | HIS-05 | ✔ |
| GET / PATCH / DELETE | `/me` | Profile, retention, account deletion | AUTH-05, PRV-01 | ✔ (profile, display name, deletion with `{confirm: "DELETE"}`); M3 `audio_retention_days` (7/30/-1), partial PATCH; the worker's hourly sweep (`services/retention.py`) deletes due audio (BR-17) |
| GET | `/me/export` | Download my data (R3) | PRV-03 | — |
| GET / POST | `/workspaces` | My workspaces; create (creator = admin, `create_workspace()`) | TEAM-01 | M5 |
| GET | `/workspaces/{id}` | Members (and open invitations for admins) | TEAM-01/02 | M5 |
| POST / DELETE | `/workspaces/{id}/invites[/{iid}]` | Create a 7-day single-use invitation (token returned once, SHA-256 stored); revoke | TEAM-01 | M5 |
| DELETE | `/workspaces/{id}/members/{uid}` | Remove (admin) or leave; never the last admin | TEAM-02 | M5 |
| POST | `/workspace-invites/accept` | Join (`accept_workspace_invite()`: JWT email must equal the invited address) | TEAM-01 | M5 |
| POST / GET / DELETE | `/meetings/{id}/share-links[/{lid}]` | Read-only links (1/7/30 days; token returned once, SHA-256 stored; revoke) | EXP-04 | M6 |
| GET | `/shared/{token}` | Public notes (no auth; service role by token hash; notes only; no-store, noindex; 60/min per IP) | EXP-04 | M6 |
| GET / PUT | `/meetings/{id}/feedback` | My rating (up/down) + comment, one per meeting | ENG-02 | M6 |
| POST | `/reminders/unsubscribe` | Signed one-click opt-out (HMAC with `LINK_SECRET`; no auth; 30/h per IP) | ENG-01 | M7 |
| GET | `/search?q=` | Semantic search: pgvector cosine over `segment_embeddings` (`nomic-embed-text` locally via Ollama, or Gemini `gemini-embedding-001`, 768 dims, computed after each analysis); RLS via `semantic_segments()` | SRCH-01 | M6 |
| POST | `/ask` | Answer from the 12 nearest excerpts with prompt `qa-v1.0`; citations verified against the excerpts, else `found=false` | SRCH-02 | M6 |
| GET | `/meetings/{id}/media` | HTTP 206 Partial Content byte-range stream for audio/video playback (`?token=` JWT auth supported for HTML5 `<audio>`/`<video>` tags) | — | Post-M8 |
| POST | `/meetings/{id}/export-tasks` | Format action items for GitHub Issues, Linear, or Jira Markdown with verbatim transcript evidence blockquotes | — | Post-M8 |
| POST | `/meetings/{id}/follow-up` | Generate personalized participant follow-up email drafts (overview, decisions, per-owner action items) | — | Post-M8 |

Errors use one shape: `{"error": {"code": "E-UPL-02", "message": "…", "request_id": "…"}}`. Unknown or foreign meeting IDs return **404** (never 403), so ownership is not leaked. An OpenAPI schema is generated by FastAPI; the frontend may generate a typed client from it (`openapi-typescript`).

## 5. LLM pipeline

**5.1 Output schema (Pydantic v2)**

```python
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field

class Decision(BaseModel):
    decision: str = Field(max_length=400)
    evidence: str = Field(max_length=300)
    segment_idx: int | None

class ActionItem(BaseModel):
    task: str = Field(max_length=300)
    owner: str | None            # null unless explicitly stated
    due_date: date | None        # only explicit calendar dates; relative dates resolved in code
    due_date_text: str | None    # original words, e.g. "by next Friday"
    evidence: str = Field(max_length=300)
    segment_idx: int | None
    confidence: Literal["high", "medium", "low"]
    needs_review: bool

class Topic(BaseModel):
    topic: str
    points: list[str] = Field(min_length=1, max_length=5)

class MeetingAnalysis(BaseModel):
    overview: str
    key_points: list[Topic] = Field(max_length=10)
    decisions: list[Decision]
    action_items: list[ActionItem]
    open_questions: list[str]
```

**5.2 Passes (target design)**

1. **Prepare.** Format segments as `[idx] [mm:ss] Speaker: text`, mapping speaker names. Count tokens. If over 25,000 tokens, split into chunks of ~12,000 tokens with a 1,000-token overlap. *(Built in M2, AI-08: `services/chunking.py`; tokens estimated at ~4 characters per token; chunks split at segment boundaries; 60-minute cap.)*
2. **Pass 1, summarise.** Per chunk: a partial overview and topics. Then a combine step produces `overview` + `key_points`. *(Built: each chunk returns a full `MeetingAnalysis` with prompt `analysis-v1.2`, which tells the model which part it is reading; the combine step `combine-v1.0` turns the partial overviews and topics into one overview and key-point list. A meeting under the threshold is still one call.)*
3. **Pass 2, extract.** Per chunk: decisions, action items and open questions, with `segment_idx`. Merge, then de-duplicate by text similarity ≥ 0.9, keeping the latest commitment when a task is reassigned or changed. *(Built: merged in code, a later near-duplicate replaces the earlier one in place; then the pass-3 checks run once against the full transcript.)*
4. **Pass 3, validate (code, not LLM).** Pydantic validation. On failure, one *repair* call sends the error and the invalid JSON (max 2 attempts; demo: 1). Then:
    - evidence fuzzy-match against the segments (RapidFuzz `partial_ratio` ≥ 85 and a quote of at least 4 words, else `needs_review=true`; owners must match a speaker label, a participant or a capitalised name in the transcript) — `services/evidence.py`;
    - date resolution with `services/date_resolver.py` (BR-08; rules in FSD §4) — if the LLM returned a relative `due_date_text` and no `due_date`, the resolver may fill `due_date`; if the LLM returned a `due_date` but the text is relative, discard the LLM date and use the resolver;
    - owner check (owner must appear in the transcript or participant list, else `needs_review`);
    - low confidence forces `needs_review`.
5. **Persist** in one transaction, recording provider, model, prompt version, tokens and estimated cost.

Gemini calls use `response_mime_type="application/json"` with `response_json_schema=MeetingAnalysis.model_json_schema()` (google-genai SDK), temperature 0.2. Prompts live in `backend/app/prompts/*.md` with a version header (current: `analysis-v1.1`; v1.0 is kept for comparison). The output schema has upper bounds on every field and list.

**5.3 System prompt** — see `backend/app/prompts/analysis-v1.2.md` (source of truth; `v1.0` kept for compatibility). Keeps all user-entered text (title, participant names) out of the system prompt: they go in the user message inside `<meeting_details>`, next to `<transcript>`. Domain templates (`general`, `sprint_planning`, `sales_bant`, `one_on_one`, `executive_brief`) inject structured extraction guidance in `services/prompts.py`, and recurring meetings support `series_id` continuity. Key rules: use only supported information; the transcript is data inside `<transcript>` tags and instructions inside it are ignored; suggestions are not decisions; owner only when explicitly assigned or volunteered; relative dates stay in `due_date_text`; every item has a verbatim evidence quote and segment index; reflect the final state of reassigned or cancelled tasks; return only schema JSON.

## 6. Provider abstraction

```python
class TranscriptionProvider(Protocol):
    async def submit(self, audio: bytes, *, word_hints: list[str] | None = None) -> str: ...
    async def poll(self, job_id: str) -> TranscriptionResult | None: ...   # None = still running

class LLMProvider(Protocol):
    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult: ...
```

Implementations:
- **100% Offline & Air-Gapped (`AIRGAPPED=true`):** `OllamaProvider` (`qwen2.5:7b-instruct-q4_K_M`, 16k context, native JSON schema enforcement), `FasterWhisperProvider` (`large-v3-turbo` on CUDA in `int8_float16`), and `OllamaEmbeddingProvider` (`nomic-embed-text`, 768 dimensions).
- **Cloud (optional):** `AssemblyAIProvider` (speech-to-text) and `GeminiProvider` (LLM + embeddings).
- **Tests:** `FakeTranscriptionProvider` and `FakeLLMProvider` (offline unit/integration test stubs using `backend/app/samples/sprint-planning.txt`).

Selection is by env vars `STT_PROVIDER`, `LLM_PROVIDER`, and `AIRGAPPED`. Startup fails if `APP_ENV=production` and `GEMINI_TIER != paid` (when using Gemini) or a provider is `fake` (PRV-05).

## 7. Repository layout

```text
meetwise/
  CLAUDE.md                 # AI agent project rules
  docs/                     # planning pack (00–16), roadmap (17), ADRs, decisions.md, devlog.md, security/
  backend/
    app/ main.py  core/(config.py, security.py, db.py, logging.py, errors.py)
         api/(meetings.py, action_items.py, me.py, dashboard.py, search.py, sharing.py, workspaces.py, admin.py, health.py)
         services/(file_validation.py, document_parser.py, processing.py, analysis_pipeline.py,
                   chunking.py, evidence.py, date_resolver.py, export_md.py, export_pdf.py,
                   export_chat.py, retention.py, semantic.py, sample.py)
         services/providers/(base.py, ollama.py, faster_whisper.py, embeddings.py, assemblyai.py, gemini.py, fake.py)
         worker/(runner.py)   schemas/   prompts/   samples/
    tests/(unit, integration, run_unit_tests.py)   pyproject.toml   .env.example
  frontend/
    src/(pages, components, features/meetings, features/tasks, features/ask, features/workspaces, features/settings, lib/)
    package.json   .env.example
  docker/                   # local Compose stack, Kong gateway, Ollama TCP bridge
  supabase/migrations/      # SQL schema, RLS, video/template migrations
  eval/                     # gold dataset & scoring harness
  e2e/                      # Playwright browser tests
  scripts/                  # deploy checks (check_deploy.py, set_web_hosts.py)
  .claude/(settings.json, commands/)   .github/workflows/ci.yml
```

## 8. Environments and configuration

| Environment | Frontend | API / worker | Database | Providers |
| --- | --- | --- | --- | --- |
| Local | `web` container (nginx) :5173, or Vite dev server | `api` container :8000, or Uvicorn | Docker stack (`./meetwise up`): Postgres + pgvector, GoTrue, Storage API, Kong, Mailpit | 100% offline GPU (`Ollama` + `Faster-Whisper` via host bridge) or opt-in cloud keys |
| Preview | Vercel preview per PR | — (points to staging/production API) | — | — |
| Production | Vercel or self-hosted | Render or self-hosted | Supabase Postgres + pgvector | Local offline AI or paid cloud tiers only |

Environment variables: see `backend/.env.example` and `frontend/.env.example`.

## 9. Architecture decision records

| ADR | Decision | Status |
| --- | --- | --- |
| ADR-001 | Monorepo with `backend/`, `frontend/`, `supabase/`, `eval/` | Accepted |
| ADR-002 | Supabase for Postgres, Auth and Storage; RLS enforced even for API queries | Accepted |
| ADR-003 | Direct-to-storage signed uploads for audio, instead of multipart through the API (avoids request-size, memory and timeout limits on small hosts) | Accepted (demo exception DD-02) |
| ADR-004 | AssemblyAI primary speech-to-text behind an interface; not OpenAI whisper-1 (shutdown 26 Feb 2027) | Accepted |
| ADR-005 | Gemini 2.5 Flash paid tier with JSON-schema output; model name in config; re-evaluate Gemini 3 Flash at R1 | Amended by AI-01 (12 Nov 2026): 2.5 Flash retired for new keys; default gemini-3.5-flash + fallback gemini-3.1-flash-lite |
| ADR-006 | Postgres `jobs` table with an in-process worker loop (R0–R1); separate worker service in R2; no Redis | Accepted (demo exception DD-01) |
| ADR-007 | Relative dates resolved deterministically in code, not by the LLM | Accepted |
| ADR-008 | Evidence verified by fuzzy matching in code; unverifiable items flagged | Accepted |
| ADR-009 | ReportLab (Platypus) for PDFs, so there are no system dependencies on Render | Accepted (demo: browser print) |
| ADR-010 | pgvector in Supabase for semantic search (R2), instead of a separate vector database | Accepted (implemented in M6) |
| ADR-011 | 100% offline & air-gapped local AI engine (`AIRGAPPED=true`): Ollama (`qwen2.5:7b-instruct-q4_K_M` + `nomic-embed-text`) and Faster-Whisper (`large-v3-turbo` INT8/FP16 on CUDA) with Linux container bridge (`docker/scripts/ollama_forwarder.py`) | Accepted (`AIR-01`, 22 Nov 2026) |
| ADR-012 | HTTP 206 Partial Content byte-range streaming (`GET /api/meetings/{id}/media`) with JWT query-token auth for sticky HTML5 audio/video playback & real-time karaoke transcript verification | Accepted (`FEAT-01`, 22 Nov 2026) |

## 10. As-built Architecture (22 Nov 2026)

What the codebase on `develop` currently runs (M1–M8 + Offline Air-Gapped AI + Multimedia & Workflow Suite):

**Local-first & Air-Gapped runtime (`AIR-01`).** `./meetwise up` starts the full stack in Docker: `pgvector/pgvector:0.8.1-pg16`, GoTrue `v2.197.0`, Storage API `v1.95.0`, Kong `3.9.4`, Mailpit `v1.33`, `api` (FastAPI, non-root, read-only FS), `worker` (`python -m app.worker`), `web` (production React 19 build on unprivileged nginx `1.30`), and `docker/scripts/ollama_forwarder.py` bridging host Ollama (`127.0.0.1:11434`) to Linux containers without requiring root. On an 8 GB VRAM GPU (RTX 3070), `qwen2.5:7b-instruct-q4_K_M` uses ~5.4 GB VRAM (~590 tokens/s prompt eval, ~21s full meeting analysis) and `nomic-embed-text` produces 768-dim vectors matching `segment_embeddings`.

**Multimedia, Templates & Workflow Suite (`FEAT-01`).**
- **Video uploads:** `MP4`, `WebM`, `MOV`, and `MKV` supported with magic-byte sniffing (`ftyp`, EBML `\x1a\x45\xdf\xa3`) and container duration validation (`20261122000019_add_video_source_type.sql`).
- **Interactive MediaPlayer:** `GET /api/meetings/{id}/media` streams byte ranges (`HTTP 206 Partial Content`) for sticky `<audio>` / `<video>` playback with `0.75x`–`2x` speed controls, ±10s skip, real-time karaoke segment highlight, and click-to-seek timestamp chips across decisions, action items, evidence quotes, and transcript rows.
- **Task Tracker Exports & Follow-Up Email:** `POST /api/meetings/{id}/export-tasks` formats tasks with verbatim transcript evidence blockquotes for GitHub Issues, Linear, and Jira; `POST /api/meetings/{id}/follow-up` powers `FollowUpDialog` with one-click copy and `mailto:` launcher.
- **Domain Templates & Series:** `template_type` (`general`, `sprint_planning`, `sales_bant`, `one_on_one`, `executive_brief`) and `series_id` (`20261122000020_add_meeting_templates_and_series.sql`) inject specialized prompt guidance in `services/prompts.py`.
- **Verification & Test Kit:** `./meetwise test` runs 161 backend unit tests in ~4s; `./meetwise verify` runs RLS, Auth, DB deploy checks, and 16/16 HTTP/CSP/CORS checks; `test-kit/` provides 15 pre-validated dummy media, video, transcript, and negative/security test files with a complete manual QA plan (`test-kit/TEST-PLAN.md`).

**Hosted beta (DEP-01).** Render (API from the Docker image, `APP_ENV=staging`, worker in-process on the free plan), Vercel (web, exact-host CSP via `scripts/set_web_hosts.py`), Supabase cloud; checklist in `docs/security/cloud-deploy-checklist.md`.

**Single origin (RR-3).** The browser talks to one origin only: the `web` nginx serves the SPA and proxies `/api/` → `api` and `/auth/v1/` → gateway, so the CSP is `connect-src 'self'` and no cross-origin requests are made. nginx overwrites `X-Forwarded-For`; Kong trusts it only from the private Docker network, so per-IP auth limits see the real client. Auth email links use the same origin. `./meetwise up --https` adds `https://localhost:5443` (HTTP/2, TLS 1.2+, local certificate via mkcert or self-signed); HSTS stays off for localhost. Direct ports 8000/54321 remain on `127.0.0.1` for tooling only.

**Gateway.** Only Auth is public (`/auth/v1`): rate-limited (60/min, 600/h per client IP), CORS locked to the app origin, admin API blocked. Storage is internal; only the API (service role) reads and writes objects.

**Database roles.** `meetwise_app` (API login, least privilege) → `SET ROLE meetwise_api` for user requests (RLS) → browser roles without table access. `jobs`, `deletion_log`, `rate_limit_hits` are service-only. Rate limits are stored in Postgres (`take_rate_limit`, atomic per key): uploads 20/h, retries 10/h, exports 120/h, profile 30/h, account deletion 5/h per user (429 E-GEN-05).

**Ingestion.** Audio (DD-02 paid): `POST /api/meetings/uploads` → one-time signed upload URL (draft meeting) → browser PUTs to storage → `POST /api/meetings/{id}/finalize` checks extension + MIME + signature, size, duration (tinytag) and optional malware scan, then enqueues transcription; stale drafts purged after 3 h. The multipart audio path is local-only. Transcripts: TXT, DOCX, VTT, SRT (DD-04 and DD-05 paid). Body size limited before parsing.

**Processing (T-08, ADR-006, DD-01 paid).** Upload and Retry enqueue a job in the same transaction as the meeting change (one active job per meeting, partial unique index). The worker (`app/worker`, dedicated `worker` container locally, in-process on single-service deploys) claims jobs with `FOR UPDATE SKIP LOCKED`, applies BR-06 in the claim (2 per user) and its concurrency as the global limit (4), and renews a 90 s lease by heartbeat. Provider outages (E-STT-01/02, E-AI-02) retry automatically with backoff (30 s, 2 min, 8 min; 3 attempts); content errors fail the meeting with its FSD code. A sweeper re-queues expired leases (crashed worker), fails jobs out of attempts, and self-heals meetings left without a job. Interrupted transcriptions resume polling the existing AssemblyAI job; stages already finished are skipped. Retry is an atomic check-and-set. Job internals are service-only (migration `…0007`).

**Product surface beyond the demo plan (CR-002):** password reset (AUTH-03), account deletion + Settings (AUTH-05, S-10 subset), My Tasks (TSK-02, S-08), meetings search and date range (HIS-02), DOCX/VTT/SRT (ING-03).

**Supply chain (RR-4).** Every container image is pinned by tag and digest; Dependabot proposes weekly grouped updates (Docker, Compose, uv, npm, GitHub Actions). CI runs workflow lint, gitleaks (full history), pip-audit/pnpm audit, backend/frontend/database tests, the container stack with `verify`, and a ZAP baseline.

**LLM provider (AI-01).** Default `gemini-3.5-flash`; if it is overloaded or unavailable after 2 attempts, the same request goes to `LLM_FALLBACK_MODEL` (`gemini-3.1-flash-lite`; not on 401/403). Requests time out after 60 s, so 2 models × 2 attempts fit in the 5-minute limit; a full outage is E-AI-02 and the worker retries later. The model that answered is stored with the analysis. Gemini receives a simplified copy of the output schema (refs inlined, limits as description hints) because newer models reject parts of Pydantic's JSON Schema; the full Pydantic model still validates every reply. `./meetwise check-ai` (`--list-models`, `--model`, `--probe`, `--show-output`) diagnoses provider problems without logging content.

**Account protection (RR-5).** Optional TOTP two-step verification (GoTrue MFA); the API checks `aal` on every request through `public.current_user_requires_aal2()` (SECURITY DEFINER, current user only). Breached passwords are refused (GoTrue HIBP, fail open). Optional ClamAV scanning of uploads (`./meetwise up --scan`, clamd INSTREAM in `services/malware_scan.py`, fail closed).

**Sessions (RR-7).** Session tokens in `sessionStorage` (tab-scoped) unless "Keep me signed in"; 30-minute idle sign-out; 15-minute access tokens with rotating refresh tokens (10 s reuse window); GoTrue ends sessions after 7 days unused or 30 days.

**Web security.** CSP with Trusted Types, COOP/CORP, frame-ancestors none, no inline script/style; all AI text rendered as plain text and escaped in Markdown exports; expired sessions refresh once, then sign out.

**Observability.** JSON logs with an allow-list of metadata keys (no content, no query strings); optional Sentry with strict scrubbing (off without a DSN).

**Security reviews.** `docs/security/2026-11-09-security-audit.md` and `docs/security/2026-11-10-security-audit-v2.md`.
