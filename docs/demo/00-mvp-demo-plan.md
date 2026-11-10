# MVP Demo Sprint — demo on Saturday 14 Nov 2026

> **Status: ACTIVE PLAN.** This sprint overrides the Sprint 1 plan in `docs/11-project-management-plan.md` until the demo is done.
> Change request **CR-001** (10 Nov 2026): a working MVP must be shown on **14 Nov 2026**, 4 days from now, instead of 13 Dec 2026.
> **CR-002 (10 Nov 2026):** the owner extended the build to a complete local MVP: password reset, account deletion + Settings, DOCX/VTT/SRT, My Tasks and meetings search were moved from CUT to IN, and the whole app runs locally in Docker (`./meetwise up`). See `docs/decisions.md` and `docs/08-technical-design.md` §10.
> After the demo, the 18-week plan resumes. Sprint 1 (16–29 Nov) becomes "harden the demo build" (see section 7).

## 1. Demo goal (one sentence)

On 14 Nov, show a signed-in user uploading a real meeting recording (or a transcript). MeetWise turns it into an overview, decisions and action items, each backed by a quoted transcript line, with unknown owners or dates flagged *Needs review*. The user edits and confirms a task and exports the notes.

## 2. Demo scope: what is IN and what is cut

| Area | IN for 14 Nov (demo build) | CUT until after the demo (back in the 18-week plan) |
| --- | --- | --- |
| Auth | Supabase email/password sign-up and sign-in; 18+ and privacy checkboxes; email confirmation **off** in the Supabase dashboard | Password reset UI, account deletion, Google sign-in |
| Ingestion | Audio MP3/WAV/M4A **≤ 25 MB, ≤ 30 min**; transcript **TXT** upload; **paste text**; consent checkbox; extension + MIME + magic-byte check | DOCX/VTT/SRT parsers, ffprobe duration check, direct-to-storage signed upload (demo uploads through the API), cancel button |
| Transcription | AssemblyAI batch with speaker labels and timestamps; polling | Word hints, provider fallback, speaker renaming |
| AI analysis | **Single** Gemini 2.5 Flash call with the JSON schema (overview, key points, decisions, action items, open questions), plus code-side checks: Pydantic validation with 1 repair retry, evidence fuzzy-match → `needs_review`, deterministic date resolver for weekday and "tomorrow" phrases, owner-in-transcript check | Chunking (30-minute cap keeps transcripts small), regenerate, cost dashboard (tokens are still logged) |
| Processing | FastAPI `BackgroundTasks` + `meetings.status` column (`uploaded → transcribing → analyzing → completed/failed`); Retry button | Durable `jobs` table + worker loop (ADR-006): first task of Sprint 1 |
| Review UI | Meeting page: header, AI banner, Overview, Key points, Decisions (with evidence), Action items table (edit owner, due date, status; Confirm; Needs-review chip), Open questions, Transcript tab with timestamps and speakers | Transcript editing, evidence click-to-seek audio, undo delete, inline editing of overview/key points (Should if time) |
| History | Dashboard with 3 stat cards + meetings list (newest first, status badge); delete meeting (row + storage object) | Search, date filters, My Tasks page, pagination |
| Export | **Markdown** download + copy, **PDF via browser print** (print stylesheet) with the disclaimer | Server-side ReportLab PDF, chat-text format |
| Security | RLS owner policies on all tables; private storage bucket; API checks ownership (404 for others) | Full cross-user automated test suite, ZAP scan (one quick manual two-user check is IN) |
| Deploy | Vercel (frontend) + Render (API), **if time on Day 4**; otherwise demo on localhost | Sentry, CI deploy pipeline |

**Rule for the 4 days: if a feature is not in the IN column, do not build it.** Note ideas in `docs/devlog.md` instead.

## 3. Day-by-day plan

Assume about 8–10 focused hours a day. Each task below is one Claude Code session and one PR (or one commit on `main` if you're short on time: PRs are recommended but optional this week).

### Day 0 — Tue 10 Nov (evening, ~3 h): setup, no code

- [ ] Create accounts and keys: **Supabase** (new project; Auth → turn OFF "Confirm email" for the demo), **AssemblyAI**, **Google AI Studio with billing enabled** (paid tier: real meeting data must not go to the free tier), optional Vercel and Render.
- [ ] Put keys in `backend/.env` and `frontend/.env` (copy from the `.env.example` files). Never paste keys into Claude Code chat.
- [ ] Record the demo meeting: 3 friends read `fixtures/transcripts/demo-sprint-planning.txt` as a role-play (4–6 min) on a phone. Save it as `fixtures/audio/demo-sprint-planning.m4a`. **Do not commit the audio** (git-ignored).
- [ ] Install: Node 22, pnpm, Python 3.12, uv, Docker Desktop, Supabase CLI, Claude Code.

### Day 1 — Wed 11 Nov: foundation (target: login works, empty dashboard)

| ID | Task | Est. |
| --- | --- | --- |
| D-01 | Scaffold `backend/` (uv, FastAPI, ruff, pytest, `/api/health`) and `frontend/` (Vite React TS, Tailwind v4, React Router, TanStack Query, supabase-js) | 1.5 h |
| D-02 | Run `supabase init` (keeps the existing migration), apply `supabase/migrations/` locally (`supabase start`, `supabase db reset`); verify RLS; create the private bucket; push to the cloud project (`supabase db push`) | 1.5 h |
| D-03 | Backend core: settings, Supabase JWT verification dependency, RLS-aware DB session (or the supabase-py client with the user's JWT), error format, CORS | 2 h |
| D-04 | Frontend: auth pages (sign up with 18+ and notice checkboxes; sign in; sign out), protected routes, app shell (sidebar + top bar + "New meeting") | 2.5 h |
| D-05 | Provider smoke script `spike/smoke.py`: AssemblyAI on the demo audio + Gemini on the demo transcript; prints JSON, latency and tokens. Proves keys and prompt work | 1 h |

**End-of-day check:** sign up → sign in → empty dashboard; `spike/smoke.py` prints valid notes JSON for the demo transcript.

### Day 2 — Thu 12 Nov: the pipeline (target: upload → notes JSON saved)

| ID | Task | Est. |
| --- | --- | --- |
| D-06 | `POST /api/meetings` (multipart: title, date, participants, consent, file or pasted text) → validate (BR-01/02, demo limits) → store the file in a private bucket at `{user_id}/{meeting_id}/{uuid}.{ext}` → create the row → schedule background processing | 2 h |
| D-07 | `services/providers/assemblyai.py` + `fake.py`; transcription step saves `transcript_segments` (speaker, start_ms, end_ms, text); status updates; errors → `failed` with code | 2 h |
| D-08 | Analysis step: Pydantic schema, prompt file `analysis-v1.0`, Gemini call with JSON schema, repair retry, **evidence matcher**, **date resolver**, owner check; persist analysis, decisions, action items. **Unit tests first** for the evidence matcher and date resolver (TC-14..19) | 3.5 h |
| D-09 | `GET /api/meetings`, `GET /api/meetings/{id}`, `GET /api/meetings/{id}/status`, `POST /api/meetings/{id}/retry`, `DELETE /api/meetings/{id}` | 1.5 h |

**End-of-day check:** with curl or `/docs`, upload the demo audio → status reaches `completed` → `GET /api/meetings/{id}` returns notes with evidence and needs_review flags. **Cut-line:** if audio isn't working by 20:00, switch the demo to transcript upload and keep audio as a "bonus".

### Day 3 — Fri 13 Nov: the product (target: full flow in the browser)

| ID | Task | Est. |
| --- | --- | --- |
| D-10 | New Meeting page (FSD S-04, demo subset): title, date, participants, Audio / Transcript / Paste tabs, limits text, provider notice, consent; upload progress; redirect to the meeting page | 2 h |
| D-11 | Meeting page (FSD S-05, demo subset): processing stepper with 3 s polling; AI banner; Overview; Key points; Decisions with evidence quotes and timestamps; Open questions; Transcript tab | 3 h |
| D-12 | Action items: table + edit drawer (task, owner, due date, status); Confirm and Confirm all; Needs-review and Not-specified display; `PATCH`/`POST`/`DELETE /api/meetings/{id}/action-items` and decision confirm | 2 h |
| D-13 | Dashboard cards + meetings list + delete; Markdown export (download + copy) + print stylesheet for PDF with the disclaimer | 2 h |

**End-of-day check:** run the full demo script (section 5) twice on localhost without touching the terminal.

### Day 4 — Sat 14 Nov: ship and rehearse (demo day)

| ID | Task | Est. |
| --- | --- | --- |
| D-14 | Deploy: API to Render (start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`), frontend to Vercel (`VITE_API_BASE_URL`), CORS for the Vercel domain. **Timebox 2 h.** If it fails, demo on localhost | 2 h |
| D-15 | Demo prep: process the demo meeting in advance as backup; record a 3-minute screen video of the full flow; check the two-user isolation manually; rehearse twice | 1.5 h |

## 4. Definition of done for the demo build

- [ ] Sign up, sign in, sign out work.
- [ ] Demo audio → completed notes in under 3 minutes; the transcript-paste path works too.
- [ ] Every decision and action item shows an evidence quote; at least one item shows *Needs review* with *Not specified* owner or date (the demo script guarantees this).
- [ ] "by Friday" in the demo transcript resolves to the correct ISO date from the meeting date.
- [ ] Editing a task and confirming it persists after reload.
- [ ] Markdown export downloads; print-to-PDF looks clean and has the disclaimer.
- [ ] User B cannot see User A's meeting (manual check: list is empty; direct URL returns not found).
- [ ] Failed processing shows a readable error and Retry works (test by setting a wrong API key once).
- [ ] Backup video recorded.

## 5. Demo script (5–7 minutes)

1. **Problem (30 s):** "Group meetings produce decisions and tasks that get lost. Existing tools need a bot in a Zoom call; we meet in person and on phones."
2. **Sign in** → empty or pre-filled dashboard.
3. **New meeting** → title "Capstone sprint planning", today's date, participants Priya, Ravi, Anita → upload `demo-sprint-planning.m4a` → tick consent → Upload. Point out the provider notice.
4. **Processing stepper** (about 1–2 min). While waiting, explain the architecture (`docs/08-technical-design.md`).
5. **Notes:** overview → decisions with quotes → action items:
    - "Ravi — send the API spec — by Friday" → show the resolved date and the evidence.
    - "Someone should update the slides" → owner **Not specified**, *Needs review*: "MeetWise never invents an owner."
    - The cancelled Firebase idea appears as an open question or not as a decision: "suggestions are not decisions."
6. **Edit** the slides task → owner Anita, due date Monday, status In progress → **Confirm**.
7. **Transcript tab** → timestamps and speakers → find the evidence line.
8. **Export** → Markdown download and print to PDF → show the disclaimer.
9. **Close (30 s):** roadmap (evaluation with F1/WER, team workspaces, pilot) and the privacy design (RLS, private storage, paid API tiers, DPDP-ready).

**Backup plan:** if the network or a provider fails live, open the pre-processed meeting; if the app fails, play the recorded video.

## 6. Demo-week risks

| Risk | Response |
| --- | --- |
| Not enough time for all tasks | Cut in this order: deploy → delete → dashboard cards → audio (keep transcript paste) |
| AssemblyAI or Gemini key/billing problems | Run D-05 smoke test on Day 1; keep the `FakeProvider` fixture for an offline demo |
| Gemini returns invalid JSON | Schema-constrained output + 1 repair retry; demo transcript tested repeatedly on Day 2 |
| Render free instance sleeps or runs out of memory | Wake it 5 minutes before the demo; audio goes straight to AssemblyAI via signed URL so the API never decodes audio |
| Live demo nerves | Pre-processed meeting + recorded video |

## 7. After the demo (Sprint 1, 16–29 Nov, revised)

Pay down demo shortcuts first: durable `jobs` table + worker (ADR-006), direct-to-storage signed uploads (ADR-003), DOCX/VTT/SRT parsers, ffprobe duration check, the automated cross-user test suite, CI, Sentry. Then continue with the original R0 scope toward Gate 1 on 13 Dec. Record each shortcut taken this week in `docs/decisions.md` under "Demo debt".
