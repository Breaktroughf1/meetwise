# 17 · Roadmap after the beta (v0.1.0-beta.1 → v0.4.0)

Status: **approved 14 Nov 2026** (decisions in §3, recorded as PLAN-01 in `docs/decisions.md`). Builds on the master schedule in
`docs/11-project-management-plan.md` §2 (sprints S1–S8, gates G1–G4) and the requirement IDs in
`docs/06-prd.md`. It is the active plan in `CLAUDE.md`. Tracking: one GitHub parent issue per
milestone (label `roadmap`), with sub-issues created when the milestone starts.

## 1. Where we are

`v0.1.0-beta.1` (tag on `main`, 14 Nov) shipped the initial local MVP. On `develop`, **Milestones M1–M8** AND the **Post-M8 Air-Gapped & Next-Level Core** are now implemented:
- **100% Offline & Air-Gapped AI Engine:** `OllamaProvider` (`qwen2.5:7b-instruct-q4_K_M`), `FasterWhisperProvider` (`large-v3-turbo` on CUDA), `OllamaEmbeddingProvider` (`nomic-embed-text`), and Docker host bridge.
- **Multimedia & Verification:** MP4/WebM/MOV/MKV video uploads, HTTP 206 media streaming, sticky click-to-seek `MediaPlayer`, karaoke transcript highlighting, and playback speed controls.
- **Workflow & Intelligence:** GitHub/Linear/Jira task exports, personalized follow-up email drafter, domain templates (`sprint_planning`, `sales_bant`, `one_on_one`, `executive_brief`), and recurring series context.

Historical M1–M8 breakdown (all built on `develop`; cloud provisioning, pilot, and milestone tags remain with the owner):

| Area | Open items (PRD IDs) | Release |
| --- | --- | --- |
| Cloud | Supabase project, hosted API + worker + web, HTTPS, email delivery | M1 |
| Demo debt | DD-02 signed direct uploads, DD-03 single LLM call, DD-06 email confirmation off | M1–M2 |
| Notes | AI-08 long meetings (chunk + merge, 60 min), AI-11 regenerate | R0 |
| Review | REV-02 edit overview / key points / decisions / questions, REV-05 edit transcript (keep original) | R0 |
| Export | EXP-01 server-side PDF, EXP-03 chat-friendly text (today: Markdown copy) | R0 |
| Transcription | STT-04 rename speakers, STT-05 name and term hints | R1 |
| History & privacy | HIS-03 full-text search, PRV-01 audio retention setting + retention job | R1 |
| Quality proof | Gold set (12 meetings), evaluation harness, prompt tuning, coverage targets (NFR-08) | R1 |
| V1 | TEAM-01..04, AUTH-06, OPS-02, EXP-04, SRCH-01/02, ENG-01..03, ING-08 | R2 |
| Pilot | PRV-03, PRV-04, ENG-04, ENG-05, analytics dashboard | R3 |
| Housekeeping | Dependabot updates (Kong 3, GoTrue, Storage API, Python 3.13+, TypeScript 7, Actions), delete merged branches, Gemini 3.x pricing for cost logging | M1 |

## 2. Milestones

Each milestone is one or two sprints, ends with a tag and a CI-green `main`, and has exit criteria
that can be checked. "Owner" marks work only the owner can do (interviews, annotation, report).

### M1 · Foundation in the cloud — S1, 16–29 Nov 2026
- Supabase cloud project: `supabase db push`, auth settings, private storage bucket
  (`docs/security/cloud-deploy-checklist.md`).
- Host API + worker and web over HTTPS (default plan: Render + Vercel, see decision Q1); HSTS on.
- DD-02: signed direct-to-storage audio uploads (ADR-003), API no longer receives audio bodies.
- DD-06: email confirmation on, real email delivery through **Resend** (Supabase custom SMTP).
- STT-05 name and term hints (participants + glossary passed to AssemblyAI).
- Dependabot triage: upgrade the stack images and Actions one group at a time, each green in CI.
- Coverage reporting in CI (backend and frontend) to track NFR-08.
- Owner: 4 user interviews.
- **Exit (M1):** the hosted app passes `scripts/check_deploy.py` in production mode; cross-user
  tests green against the cloud database; demo flow works on the hosted URL.

### M2 · Trusted notes complete — S2, 30 Nov – 13 Dec 2026 → Gate 1, tag `v0.1.0`
- AI-08 / DD-03: long meetings: chunk by time, analyse per chunk, merge with de-duplication and
  evidence kept per item; cap raised to 60 minutes.
- AI-11: regenerate notes (new analysis version; user edits are kept or explicitly replaced).
- REV-02: edit overview, key points, decisions, open questions (edits marked as human-edited).
- REV-05: edit the transcript; the original text stays stored; evidence re-checked after edits.
- EXP-01: server-side PDF (ReportLab, licence BSD) matching the Markdown export; EXP-03 chat text.
- Owner: 4 interviews.
- **Exit (Gate 1):** PRD §5 checklist 100%; spend ≤ USD 30; `v0.1.0` tagged.

### M3 · Hardening and gold set — S3, 14–27 Dec 2026
- STT-04 rename speakers (stored per meeting, applied to transcript, notes and exports).
- HIS-03 full-text search over titles, transcripts and notes (Postgres full-text, RLS-safe).
- PRV-01 audio retention setting (7 / 30 days / keep) and the retention job in the worker.
- Accessibility pass (keyboard, screen reader, contrast) with automated axe checks in CI.
- Long-meeting and failure-injection tests (provider timeouts, worker crashes mid-chunk).
- Owner: annotate 12 gold meetings (double-reviewed); evaluation guidelines in tab 14.
- **Exit:** gold set complete; zero P1 defects.

### M4 · Proof and submission — S4, 28 Dec 2026 – 10 Jan 2027 → Gate 2, tag `v0.2.0`
- Evaluation harness in `eval/`: action-item and decision F1, evidence precision, owner/date
  accuracy, hallucination rate, WER for transcription (TC-xx in tab 14).
- Prompt tuning, at most 3 iterations, each re-scored on the gold set; prompt versions bumped.
- Security audit v3 (cloud configuration, RLS, secrets, dependency review).
- Owner: report, slides, demo video.
- **Exit (Gate 2):** objectives O-2 to O-7 met or explained; `v0.2.0` tagged.

### M5 · Team workspaces — S5, 11–24 Jan 2027
- TEAM-01..04: workspaces, invitations by email, roles, personal vs workspace upload, task owner
  linked to a member; all with RLS and cross-workspace isolation tests.
- AUTH-06: sign in with Google.
- OPS-02: usage caps per user/workspace (E-UPL-05).
- **Exit:** two-user workspace test passes, RLS included.

### M6 · Share and find — S6, 25 Jan – 7 Feb 2027
- EXP-04: read-only share links (expiring, revocable, no account needed).
- SRCH-01 semantic search (pgvector in Supabase; embeddings provider, see Q4).
- SRCH-02 ask questions across meetings, answers with evidence links.
- ENG-02 in-app feedback; ENG-03 privacy-preserving product analytics.
- Owner: 5 usability sessions (hypothesis H3).
- **Exit:** usability sessions done; search relevance spot-check passes.

### M7 · Pilot readiness — S7, 8–21 Feb 2027 → Gate 3, tag `v0.3.0`
- ENG-01 due-task email reminders (worker `reminder` jobs).
- ING-08 record audio in the browser (if time).
- Final privacy notice, terms, grievance contact (PRV-04); paid AI tiers in production (PRV-05).
- Load test: 20 concurrent processing jobs (NFR-02); availability monitoring.
- Owner: recruit 30–50 pilot users.
- **Exit (Gate 3):** R2 Musts and Shoulds pass; privacy notice live; load test passes.

### M8 · Pilot and decision — S8 + close, 22 Feb – 14 Mar 2027 → Gate 4, tag `v0.4.0`
- PRV-03 download my data; ENG-04 onboarding; ENG-05 pricing page; analytics dashboard.
- Weekly fixes from pilot feedback.
- Owner: exit survey, metrics analysis, go/no-go, closure report.
- **Exit (Gate 4):** go/no-go decision recorded.

## 3. Decisions (approved by the owner, 14 Nov 2026)

| # | Question | Decision |
| --- | --- | --- |
| Q1 | Hosting | Render (API + worker) + Vercel (web) + Supabase cloud, as in the technical design |
| Q2 | Paid AI tiers | Switch at M7 for the pilot; free tier with the honest notice (AI-03) until then |
| Q3 | Email provider | Resend (via Supabase custom SMTP for auth emails; reminders in M7) |
| Q4 | Embeddings for semantic search (M6) | Gemini embeddings |
| Q5 | Tracking | One GitHub parent issue per milestone (label `roadmap`), sub-issues created when a milestone starts |

## 4. How each item is built

Same rules as the beta (`CLAUDE.md`): one task ID per branch and commit, tests in the same change,
spec changes proposed and recorded in `docs/decisions.md`, CI green after every merge, `develop`
merged to `main` only at a milestone tag (signed by the owner).
