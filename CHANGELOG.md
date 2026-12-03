# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow SemVer.

## [Unreleased]

## [v1.4.3] — 2026-12-03
The pricing page and waitlist are removed: MeetWise offers no paid plans. The paper keeps citing
v1.4.2 (https://doi.org/10.5281/zenodo.24766534); the analysis and results are unchanged.

### Removed
- The pricing page and its waitlist (ENG-05): MeetWise offers no paid plans. Its links, the
  `/api/waitlist` endpoint, the waitlist totals on the admin metrics page and in the data export,
  and the `waitlist_joined` event are gone; migration 023 drops the table. No payment was ever
  taken. The privacy notice no longer mentions it (version v0.4).

### Changed
- Specs: PRD ENG-05 and the FSD pricing screen are marked removed.
- Copyright holder written with its registered name, BreaktroughF1 LLP (the GitHub organisation
  stays `Breaktroughf1`). Zenodo DOI 10.5281/zenodo.24766534 for v1.4.2 in the citation.

## [v1.4.2] — 2026-12-02
Bug fix release. Cite this version in the paper.

### Fixed
- Saved changes could look unsaved: the API committed after sending the response (FastAPI's
  default scope for `yield` dependencies), so a page that re-read right away could get the old
  row. Seen in CI as "Confirm all" leaving one task unconfirmed. Every endpoint now commits
  before it responds; a test checks all routes.

## [v1.4.1] — 2026-12-02
Security fixes and the paper's final evaluation data.

### Security
- minimatch 11.0.9 (high: quadratic compile time for long wildcard patterns) and cross-spawn 7.1.2
  (critical: command injection on Windows batch files), both forced with pnpm overrides; both
  are build and lint tools, not shipped in the app.

### Changed
- Dependency updates: Sentry React 11.20, lucide-react 1.82, eslint 10.16, vitest coverage 5.1.2,
  httpx 0.29.0, reportlab 5.1.2, GoTrue 2.199.0, Storage API 1.101.1.

### Added
- `./meetwise eval judging`: blind judging sheets (the system's flags, match and score hidden), a
  reproducible sample for a second annotator, merging answers into review.csv without overwriting,
  and Cohen's kappa on `human_faithful`.
- `eval/judge/`: the annotators' blind faithfulness judgements (261 items, second annotator on 52,
  κ = 1.00), the data behind `eval/RESULTS.md` §3 and §9.
- `scripts/paper.sh --asr-runs N`.

### Changed (evaluation)
- `eval/RESULTS.md` is final: corrected WER (0.216), end-to-end results with 3 runs, human
  faithfulness results broken down by kind, and the error analysis of missed decisions.

## [v1.4.0] — 2026-11-29
The evaluation behind the research paper, and air-gap fixes it found. Results draft: `eval/RESULTS.md`.

### Fixed
- **Air-gapped mode sent library traffic (found by the paper's packet capture):** onnxruntime 1.32,
  used by Whisper's voice-activity filter, sends telemetry to Microsoft, and loading the speech
  model asked the Hugging Face Hub for its latest revision. `ORT_DISABLE_TELEMETRY=1` and
  `HF_HUB_DISABLE_TELEMETRY=1` are set in the image and before the import; with `AIRGAPPED=true`
  the speech model loads from the local cache only. No meeting content was sent. A second capture
  shows no outbound traffic.
- Evaluation: WER is scored on the spoken words only (timestamps and speaker labels were counted
  as words); a timed-out analysis is counted, not averaged, in the systems table.
- Packet capture: stops tcpdump by closing its pipe (AppArmor refuses signals to tcpdump, even
  from root); an empty capture is reported as failed, not clean; the report names the container
  behind outbound packets. `paper.sh` no longer hangs on check-ai; `--only N` reruns one step.

### Added
- **Evaluation for the paper (EVAL):** paired Baseline A (no verification) vs full system on the
  same model output; evidence threshold sweep (60-95); flag precision/recall, review load and
  unflagged precision; a `human_faithful` column with `python -m evaluation.human`; inter-annotator
  agreement (`python -m evaluation.agreement`).
- `python -m evaluation.ami`: imports 140 AMI meetings (CC BY 4.0) as reference meetings, with role
  owners, for reproducible public results; `eval/PAPER.md` lists the submission's experiments.
- `scripts/paper.sh`: one script that prepares (checks, models, AMI data and audio), runs (Baseline
  A vs full system, threshold sweep, WER on AMI audio) and records (benchmark under packet
  capture) everything automatic for the paper, then builds the tables; `./meetwise eval <module>` runs the harness in the
  API image; `python -m evaluation.tables` writes the tables as Markdown and LaTeX.
- `./meetwise bench <file>`: per-stage time, real-time factor and peak GPU memory.
- `./meetwise airgap-capture`: packet capture on the MeetWise network plus Ollama connection
  sampling; reports any internet endpoint (headers only).

## [v1.3.2] — 2026-11-28
Audit fixes found while checking the research paper's claims against the code (AUD-01..AUD-04).

### Fixed
- **AUD-01:** `AIRGAPPED=true` is enforced: start-up refuses cloud AI providers, a non-local
  `OLLAMA_BASE_URL`, Resend, an external SMTP server and Sentry (it was only read by speaker detection).
- **AUD-02:** chunk sizes come from the model's context window. With Ollama (16,384 tokens) a 12k to
  25k-token transcript used to go in one call and be truncated without an error; the prompt reserve
  covers the largest custom template, and Ollama's reply is capped to the reserved room.
- **AUD-03:** evidence quotes shorter than 4 words are never verified ("Yes." matched with 100).
- **AUD-04:** owners must be a speaker label, a participant or a capitalised name in the transcript;
  "the team" and "the pricing page" no longer pass as verified owners.

## [v1.3.1] — 2026-11-28
Maintenance release: CI green again on the public repository.

### Fixed
- CI installs the `gpu` and `diarization` extras explicitly; `--all-extras` could not resolve since
  `diarization-gpu` conflicts with them by design.

### Changed
- Supabase Storage API v1.98.7 → v1.98.9 (patch; pinned by digest).
- reportlab 5.1.0 → 5.1.1 (patch).

## [v1.3.0] — 2026-11-28
MeetWise is open source under AGPL-3.0.

### Added
- `LICENSE` (GNU AGPL-3.0-only), `THIRD_PARTY_NOTICES.md` (libraries, services and AI models with their
  licences, all compatible), `CONTRIBUTING.md` (project rules, DCO sign-off), `SECURITY.md` (private
  vulnerability reporting), `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), issue and pull request
  templates.
- "Source code (AGPL-3.0)" link on the sign-in pages, public pages and Settings (AGPL section 13);
  `VITE_SOURCE_URL` points it at a fork.

- `CONTRIBUTORS.md`; copyright held by Breaktroughf1 and the contributors.

### Fixed
- Media playback reads only the requested byte range from storage (2 MB chunks) instead of the whole
  recording; whole-file responses are streamed.
- The sign-up trigger caps the profile name (80) and notice version (32); CHECK constraints enforce it.
- "Assigned to me" ignores a first name shared with another participant of the meeting.

### Changed
- FSD: Templates screen (S-14), shared interface text, S-05 *More actions*, S-08 matching rule.
- README: install from `main`, hardware requirements, licence and contributing sections; privacy text
  reflects the local-first default.
- `license = "AGPL-3.0-only"` in `backend/pyproject.toml` and `frontend/package.json`.

## [v1.2.0] — 2026-11-28
GPU speaker detection, sturdier model setup, and the roadmap closed out.

### Added
- **GPU speaker detection (STT-03):** with `./meetwise up --gpu --diarize`, pyannote runs on the GPU
  (CUDA 12.6 build of PyTorch, shared with faster-whisper). It falls back to the CPU if the GPU
  can't be used or runs out of memory. `DIARIZATION_DEVICE=auto|cpu|cuda`.
- `./meetwise fetch-models`: one-time download of the speech and speaker models.

### Changed
- The image build keeps uv's download cache between builds and retries slow downloads (10 retries,
  10-minute timeout), so a dropped large download resumes instead of starting over.
- CI also runs the password-reset and two-step verification browser tests.
- Every engineering item of roadmap milestones M1–M8 is built and tested; the remaining items are
  owner tasks (cloud accounts, interviews, gold-set annotation, pilot, go/no-go).

### Fixed
- Hide the torchcodec and degrees-of-freedom library warnings in worker logs; onnxruntime telemetry off.
- Model-load failures log a short reason (`error_detail`), so a missing GPU or model says why.
- The two-step verification browser test registers with a name (S-01).

## [v1.1.0] — 2026-11-27
Local speaker detection for offline transcripts.

### Added
- **Local speaker detection (STT-03)** for faster-whisper: `./meetwise up --diarize` (or
  `STT_DIARIZATION=pyannote`) labels transcript lines "Speaker 1", "Speaker 2"… with pyannote.audio
  4.1 on the CPU build of PyTorch; offline after a one-time gated model download (`HF_TOKEN`);
  telemetry off; falls back to one speaker if detection fails.

### Changed
- Dependencies: pgvector 0.8.7-pg16, Storage API 1.98.7, ClamAV and postgres:16-alpine digest
  refreshes; Dependabot now ignores PyAV 19, cuBLAS ≥ 12.5, Postgres ≥ 17 and nginx odd releases.
- PRD STT-03/STT-04: speaker labels are Speaker 1, 2… (local) or Speaker A, B… (AssemblyAI).

## [v1.0.0] — 2026-11-26 (production release)
Milestones M1–M8 of the post-beta roadmap, the offline air-gapped local AI engine, multimedia and
workflow features, the UI/UX overhaul and a pre-release audit. Runs in Docker (`./meetwise up`,
`--gpu` for NVIDIA transcription).

### Added
- **User-managed meeting templates:** create, edit, duplicate and delete custom templates
  (`/templates`), pick one when creating a meeting, filter meetings and the dashboard by template.
- **Tasks page:** "My Tasks" renamed "Tasks"; *Assigned to me* filter (linked to you, or owner name
  matching your display name) with "Linked to you" / "Matches your name" chips.
- **Name at sign-up** (and on the Google Welcome step), used to match tasks to you.
- **GPU transcription in Docker** (`./meetwise up --gpu`, CUDA 12.4 cuBLAS + cuDNN 9) with automatic
  CPU fallback; speech-model cache volume kept across `reset`; `check-stt` reports the first-run
  model download.
- **UI/UX overhaul:** one design-token source with dark mode, shared primitives, evidence "receipts",
  rebuilt navigation and every screen (`docs/ui-overhaul/README.md`).
- **Tests:** the owner's test kit (`test-kit/`) runs in backend integration tests and in a new browser
  script (`e2e/test-kit.cjs`); both browser flows run in CI.
- **100% Offline & Air-Gapped Local AI Engine:**
  - `OllamaProvider` (`qwen2.5:7b-instruct-q4_K_M`, 16k context window, strict Pydantic JSON schema enforcement, automatic retries).
  - `FasterWhisperProvider` (`large-v3-turbo` on CUDA in `int8_float16` for local GPU speech-to-text).
  - `OllamaEmbeddingProvider` (`nomic-embed-text`, 768-dim local embeddings for semantic search & Ask AI).
  - `AIRGAPPED=true` configuration mode, Linux Docker-to-host Ollama TCP bridge (`docker/scripts/ollama_forwarder.py`), and `./meetwise test` unit test runner.
- **Video Meeting Upload:** support for MP4, WebM, MOV, and MKV video uploads with magic-byte sniffing, container duration validation, and dedicated Video upload tab in `NewMeetingPage` (`20261122000019_add_video_source_type.sql`).
- **Interactive Multimedia Playback & Karaoke Sync:** `GET /api/meetings/{id}/media` with HTTP 206 Partial Content byte-range streaming, sticky `MediaPlayer` (audio/video, 0.75x–2x speed, ±10s skip, volume), real-time karaoke transcript highlighting, and click-to-seek evidence/action-item timestamps.
- **Workflow Task Exports & Follow-Up Email Drafter:** `POST /api/meetings/{id}/export-tasks` (GitHub Issues, Linear, Jira Markdown with evidence blockquotes), `POST /api/meetings/{id}/follow-up`, and `FollowUpDialog` with one-click copy and `mailto:` launcher.
- **Meeting Domain Templates & Series Continuity:** `template_type` (`general`, `sprint_planning`, `sales_bant`, `one_on_one`, `executive_brief`) and `series_id` (`20261122000020_add_meeting_templates_and_series.sql`) with persona-specific prompt guidance.
- **M1 Foundation:** Render, Vercel and Supabase deploy configuration with automated checks; direct
  signed uploads to storage; email confirmation on by default with branded templates; names and terms
  as transcription hints; coverage floors in CI.
- **M2 Trusted notes:** long meetings (chunk and merge, up to 60 minutes and 50 MB); regenerate; edit
  overview, key points, open questions and decisions; edit the transcript (original kept, evidence
  re-checked); PDF and chat-text export.
- **M3 Hardening:** rename speakers; full-text search inside transcripts and notes; audio retention
  setting with an automatic purge; accessibility checks (axe) in unit and browser tests;
  failure-injection tests.
- **M4 Proof:** gold-set evaluation scoring (`backend/app/evaluation`) and security audit v3.
- **M5 Teams:** workspaces with email-bound invitations, shared meetings and tasks assigned to
  members; monthly audio usage cap; Google sign-in with a welcome step.
- **M6 Share and find:** read-only share links; feedback on notes; semantic search and "Ask your
  meetings" with sources; privacy-friendly product analytics.
- **M7 Pilot readiness:** daily due-task email reminders with one-click unsubscribe; record audio in
  the browser; draft privacy notice, terms and grievance contact; load test (20 concurrent jobs);
  uptime monitoring.
- **M8 Pilot tools:** download my data (JSON); first-run guide and sample meeting; pricing page with
  a waitlist (no payments); admin metrics dashboard (aggregates only).

### Changed & Removed
- Removed legacy demo artifacts (`docs/demo/`, `spike/`, `fixtures/`, `backend/scripts/seed_demo.py`, `./meetwise seed`, demo-mode UI banner, and superseded `analysis-v1.1.md` prompt).
- Updated Docker stack images (GoTrue 2.198, Storage API 1.98.5, Mailpit 1.34, Kong 3.9.5) and
  dependencies (FastAPI 0.165, Vite 8.3, Vitest 5.1 and others); Python stays 3.12, Node 24 LTS,
  TypeScript 6 (TypeScript 7 waits for typescript-eslint).

### Fixed
- Local faster-whisper transcription (E-STT-01): missing package, read-only model cache, PyAV 19 API
  break (pinned below 19), lost in-process jobs after a worker restart.
- Media Range requests: suffix ranges, 416 for unsatisfiable ranges.
- Issue-tracker export: honest `confidence:` label, `unconfirmed` / `needs-review` labels, real
  evidence blockquotes.
- CI back to green (secrets scan allowlist for a test placeholder, lint, long-meeting tests, coverage
  now counts async code: 94.7%).

### Security
- Audits v3 (M1–M3) and v4 (M5–M8): no high or medium findings; all low findings fixed.
- Pre-release audit (2026-11-26): custom template instructions kept out of the system prompt
  (delimited in the user message); meetings accept only built-in or own templates; follow-up email
  returns plain text with an escaped HTML email; dependency audits (pip-audit, pnpm audit) and full
  gitleaks history scan clean.

## [v0.1.0-beta.1] — 2026-11-14 (MVP demo build, first beta)
Pre-release of R0, presented on 14 Nov 2026. Runs fully locally in Docker (`./meetwise up`).

### Added
- **Core flow:** sign up (18+ gate, privacy notice), upload audio (MP3/WAV/M4A ≤ 25 MB, ≤ 30 min) or a
  transcript (TXT, DOCX, VTT, SRT) or pasted text, with consent; transcription (AssemblyAI) and
  evidence-backed notes (Gemini): overview, key points, decisions, action items, open questions.
- **AI faithfulness:** every decision and task carries a quote verified against the transcript;
  relative dates resolved in code from the meeting date; owners never invented (*Not specified*,
  *Needs review*); prompt v1.1 with transcript kept as untrusted data.
- **Review:** edit/confirm tasks and decisions, add/delete tasks, Confirm all, transcript search and
  evidence links; Markdown export and print to PDF with the AI disclaimer.
- **More screens:** dashboard, meetings search and date filter, My Tasks, Settings (display name,
  two-step verification, account deletion), password reset.
- **Processing:** durable job queue and worker (leases, heartbeats, automatic retries, crash recovery),
  per-user concurrency limit; Gemini 3.5 Flash with automatic fallback to 3.1 Flash-Lite; explicit
  free-tier mode with an honest user notice (`GEMINI_TIER=free`).
- **Security:** RLS on every table with a least-privilege API role; single browser origin with strict
  CSP and Trusted Types; TOTP two-step verification enforced by the API; breached-password check;
  optional ClamAV upload scanning; tab-scoped sessions with idle sign-out; shared rate limits;
  containers non-root and read-only; images pinned by digest.
- **Operations:** `./meetwise` CLI (`up`, `verify`, `seed`, `check-ai`, `check-stt`, `--https`,
  `--scan`), content-free diagnostics, CI with secrets scan, dependency audit, tests, container stack
  and OWASP ZAP; demo guide in `docs/demo/demo-guide.md`.

### Known limitations
- Single LLM call per meeting (≤ 30 min audio); audio is uploaded through the API (DD-02, DD-03).
- Email confirmation off for the demo (DD-06); cost estimates blank for Gemini 3.x until pricing is
  confirmed; real-provider quality not yet measured on the gold set.

## Planned
- ~~`v0.0.1-demo`~~ shipped as `v0.1.0-beta.1` — MVP demo build (14 Nov 2026)
- `v0.1.0` — R0 MVP (13 Dec 2026)
- `v0.2.0` — R1 academic release (10 Jan 2027)
- `v0.3.0` — R2 V1 beta (21 Feb 2027)
- `v0.4.0` — R3 pilot (14 Mar 2027)
