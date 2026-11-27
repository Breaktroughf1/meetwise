# 09 · Project Scope Statement & WBS

> Snapshot of the planning pack, 10 Nov 2026 (extended with offline air-gapped AI and multimedia workflow features on `develop`).

The project delivers 14 deliverables across four releases (plus the 14 Nov demo build). The work is broken into 8 work packages totalling about 360 hours. Anything not listed as in scope here is out of scope, and changes go through the change process in doc 11.

## 1. Product scope description

MeetWise is a responsive web application. Signed-in users upload meeting audio or transcripts and receive AI-generated notes — overview, key points, decisions, action items and open questions — each grounded in transcript evidence. Users review, edit and confirm the notes, track task status, search their history and export or share the result. V1 adds team workspaces, share links, semantic search and reminders.

## 2. Deliverables and acceptance criteria

| ID | Deliverable | Release | Acceptance criteria | Accepted by |
| --- | --- | --- | --- | --- |
| DL-00 | Demo build (CR-001) | 14 Nov 2026 | Demo plan §4 checklist passed; backup video recorded | Owner, demo audience |
| DL-01 | Approved planning pack | M0 | All docs approved; Charter signed | Owner, supervisor |
| DL-02 | Provider spike report | M1 | 3 sample recordings run through AssemblyAI and Gemini; WER, latency and cost recorded; go decision on providers | Owner |
| DL-03 | Deployed skeleton (auth, dashboard shell, CI/CD) | M1 | Public HTTPS URL; sign-up and sign-in work; CI green | Owner |
| DL-04 | MVP application | R0 | PRD section 5 checklist 100% passed | Owner, supervisor (demo) |
| DL-05 | Test suite and CI pipeline | R0, then each release | Coverage targets in NFR-08; all tests green on `main` | Owner |
| DL-06 | Gold evaluation dataset (12 meetings, min 10, with reference notes) | R1 | Annotation guide followed; two-pass review; consent records on file | Owner, supervisor |
| DL-07 | Evaluation report | R1 | WER, P/R/F1, faithfulness, latency and cost reported with method and limitations | Supervisor |
| DL-08 | Academic release (R1) | R1 | All R1 requirements pass; O-2 to O-6 met or variance explained | Supervisor |
| DL-09 | Academic submission package | M3 | Report, slides, demo video (≤ 8 min), repo link, setup guide, user manual | Supervisor, panel |
| DL-10 | Security and privacy review | R1, R3 | Doc 15 checklist passed; cross-user tests pass; privacy notice published | Owner |
| DL-11 | V1 beta (R2) | R2 | All R2 *Must* and *Should* pass; pilot onboarding ready | Owner |
| DL-12 | Pilot programme and results | R3 | ≥ 30 users onboarded; metrics O-8 collected; feedback synthesised | Owner |
| DL-13 | Go/no-go recommendation | M5 | Written decision with evidence, next-phase plan or closure plan | Owner (supervisor and incubation cell informed) |
| DL-14 | Project closure report and lessons learned | M5 | Final budget, schedule variance, lessons, archived repo and docs | Owner |

## 3. In scope

- Everything in PRD releases R0–R3 (73 functional and 12 non-functional requirements).
- English-language meetings up to 60 minutes; audio (MP3, WAV, M4A; WEBM and OGG from R1) and transcripts (TXT, DOCX, VTT, SRT, pasted text).
- Single production environment plus local development and frontend preview deploys.
- Evaluation dataset creation, scoring scripts and report.
- Pilot of up to 50 users, free of charge.
- Documentation: this pack, ADRs, README, setup guide, user manual, privacy notice, terms of use.

## 4. Out of scope (with the trigger that would bring each in)

| Item | Reason | Revisit when |
| --- | --- | --- |
| Live meeting bots or real-time transcription | Complexity, consent friction | After Gate 4 "go" |
| Calendar sync, Jira, Trello, Notion, Slack integrations | Integration effort per tool | After Gate 4; Notion and Trello export first |
| Native iOS or Android apps | Responsive web covers MVP needs | After Gate 4 |
| Payments and subscriptions | No paid plans before Gate 4 | After Gate 4 (Razorpay) |
| Languages other than English; translation | Evaluation effort | V2, starting with Hinglish and Hindi |
| Enterprise SSO, admin console, SOC 2 or ISO certification | Not needed for target segments | When a B2B customer requires it |
| Multiple simultaneous LLM providers or model routing | One active provider plus a configured fallback is enough | If cost or quality data justifies it |
| Automatic task sending to non-users (email or WhatsApp) | Consent and spam risk | V2, opt-in only |
| Speaker identification by voice (who is Speaker A) | Biometric data concerns | Not planned |

## 5. Constraints and assumptions

As in Charter section 7 and the Overview assumptions A-01 to A-06. Scope-specific: maximum 60 minutes and 50 MB per file (demo: 30 min / 25 MB); maximum 20 workspace members; pilot capped at 50 users and 300 audio-minutes per user per month.

## 6. Work breakdown structure

1. **WP1 Project management** — 1.1 Initiation and planning pack · 1.2 Weekly status and sprint ceremonies · 1.3 Gate reviews (4) · 1.4 Risk and change management · 1.5 Closure
2. **WP2 Discovery and design** — 2.1 User interviews (8) · 2.2 Wireframes for S-01 to S-10 · 2.3 Provider spike (DL-02) · 2.4 ADRs and schema design
3. **WP3 Platform and foundation** — 3.1 Repo, CLAUDE.md, CI/CD · 3.2 Supabase project, migrations, RLS · 3.3 Auth flows · 3.4 App shell and design tokens · 3.5 Deployment (Vercel, Render) · 3.6 Monitoring (Sentry, logs)
4. **WP4 Ingestion and transcription** — 4.1 Meeting creation and upload · 4.2 File validation (signature, duration) · 4.3 Transcript parsers · 4.4 Job runner · 4.5 Transcription providers and polling · 4.6 Speaker labels and renaming
5. **WP5 AI analysis** — 5.1 Schemas and prompts · 5.2 Chunking and merge · 5.3 Evidence verification · 5.4 Date resolver · 5.5 Repair and retries · 5.6 Regenerate logic · 5.7 Injection defences
6. **WP6 Product features** — 6.1 Dashboard · 6.2 Meeting detail and editing · 6.3 Action-item editor and My Tasks · 6.4 History and search · 6.5 Export (PDF, Markdown, chat) · 6.6 Settings, retention, deletion · 6.7 V1: workspaces, share links, semantic search, reminders, feedback, caps
7. **WP7 Quality and evaluation** — 7.1 Unit and integration tests · 7.2 E2E tests (Playwright) · 7.3 Gold dataset and annotation · 7.4 Scoring scripts · 7.5 Security and accessibility testing · 7.6 Usability sessions
8. **WP8 Delivery and pilot** — 8.1 Academic report, slides, demo video · 8.2 Privacy notice and terms · 8.3 Pilot recruitment and onboarding · 8.4 Pilot support and analytics · 8.5 Go/no-go analysis

## 7. WBS dictionary (work-package level)

| WP | Description | Main deliverables | Estimate (h) | Window |
| --- | --- | --- | --- | --- |
| WP1 | Plan, monitor and control the project | DL-01, DL-13, DL-14 | 30 | Throughout |
| WP2 | Validate the problem and fix key design choices early | DL-02, wireframes, ADRs | 25 | Sprint 1 |
| WP3 | A secure, deployed base that every feature builds on | DL-03 | 35 | Demo week + Sprint 1 |
| WP4 | Get any supported file to a clean, timestamped transcript | Part of DL-04 | 40 | Demo week, Sprints 1–2 |
| WP5 | Turn transcripts into faithful, validated notes | Part of DL-04 | 50 | Demo week, Sprints 2–3 |
| WP6 | The user-facing workflow, from upload to export, plus V1 features | DL-04, DL-11 | 95 | Demo week, Sprints 2–7 |
| WP7 | Prove the product works, and how well | DL-05, DL-06, DL-07, DL-10 | 50 | Sprints 2–4, 7 |
| WP8 | Ship the academic package and run the pilot | DL-09, DL-12 | 35 | Sprints 4, 7–8 |
| | **Total** | | **360** | |

## 8. Scope control

Scope is baselined at M0 and re-baselined at each gate. Any new feature request is logged as a change request with impact on hours, dates and risk (doc 11). Rule of thumb for a solo builder: **a new Must means an existing item moves to Should or later**.
