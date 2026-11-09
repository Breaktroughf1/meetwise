# 02 · Project Charter

> Snapshot of the planning pack, 10 Nov 2026. CR-001 adds a demo build on 14 Nov 2026 (milestone M0a).

This charter authorises the MeetWise project. It runs from 16 Nov 2026 to 14 Mar 2027 (after a planning and demo week from 10 Nov), with a cash ceiling of USD 300. The project owner has full authority to deliver it in four gated phases.

## 1. Project identification

| Field | Value |
| --- | --- |
| Project name | MeetWise: AI-based meeting summarisation and action-item generator |
| Project type | Full-stack LLM web application; final-year project with a startup path |
| Sponsor and project manager | Project owner (you) |
| Academic supervisor | *To be named* (faculty guide) |
| Development team | Project owner, with Claude Code as the AI coding assistant |
| Start / end | 16 Nov 2026 / 14 Mar 2027 (17 build weeks, after a planning week from 10 Nov) |
| Charter date | 10 Nov 2026 |
| Repository | https://github.com/Breaktroughf1/meetwise |

## 2. Purpose

Build and validate a web application that accepts a meeting recording or transcript and returns a reviewed set of notes: an overview, key points, decisions, action items (task, owner, due date, status) and open questions. Each item carries supporting evidence from the transcript. The project must satisfy the academic brief and produce evidence for a go/no-go decision on commercialisation.

## 3. Objectives (SMART)

| ID | Objective | Measure | Target | By |
| --- | --- | --- | --- | --- |
| O-0 | Demo the core flow (CR-001) | Demo plan §4 checklist | 100% | 14 Nov 2026 |
| O-1 | Deliver the MVP workflow end to end | MVP acceptance checklist (doc 06, section 5) | 100% of items pass | 13 Dec 2026 |
| O-2 | Show accurate action-item extraction | F1 on the gold set of 12 meetings, minimum 10 (doc 14) | ≥ 0.80; owner correct in ≥ 90% of matched items | 10 Jan 2027 |
| O-3 | Keep the AI faithful | Share of extracted decisions and tasks with no support in the transcript | ≤ 5% | 10 Jan 2027 |
| O-4 | Keep transcription usable | Word error rate (WER) on the gold set | ≤ 15% clean audio; ≤ 25% noisy audio | 10 Jan 2027 |
| O-5 | Keep user data isolated | Cross-user access tests (API and database RLS) | 0 failures | 13 Dec 2026, re-run each release |
| O-6 | Process quickly | Time from upload to completed notes for a 30-minute recording | p95 ≤ 5 minutes | 10 Jan 2027 |
| O-7 | Submit the academic package | Report, demo video, repo, evaluation results | Accepted by supervisor | 10 Jan 2027 (confirm A-02) |
| O-8 | Test demand | Pilot users; second meeting within 14 days; week-4 retention; stated willingness to pay ≥ ₹149/month | ≥ 30; ≥ 40%; ≥ 25%; ≥ 10 users | 14 Mar 2027 |

## 4. High-level scope

**In scope:** email/password accounts; upload of MP3, WAV, M4A audio (≤ 50 MB and ≤ 60 min) and TXT, DOCX, VTT or SRT transcripts; transcription with timestamps and speaker labels; LLM summary and extraction with evidence; review and edit; task status; meeting history and search; PDF and Markdown export; deletion and retention controls; evaluation. In V1: shared team workspaces, share links, cross-meeting search and email reminders.

**Out of scope:** live meeting bots or real-time capture; calendar sync; Jira, Trello or Notion integrations; mobile apps; languages other than English; payments (the pilot is free; pricing is tested by survey and pre-orders). Details in doc 09.

## 5. Milestones and gates

| ID | Milestone | Date | Gate decision |
| --- | --- | --- | --- |
| M0 | Charter and planning pack approved | 15 Nov 2026 | Start build |
| M0a | **Demo build shown** (CR-001) | 14 Nov 2026 | Feedback into Sprint 1 |
| M1 | Demo debt paid; skeleton deployed with CI | 29 Nov 2026 | Confirm providers |
| M2 | **Gate 1: MVP feature-complete** (release R0) | 13 Dec 2026 | Continue with Option C, or cut to Option B |
| M3 | **Gate 2: academic release** (R1) and submission package | 10 Jan 2027 | Submit; decide whether to continue to V1 |
| M4 | **Gate 3: V1 beta** (R2) ready for pilot | 21 Feb 2027 | Open the pilot |
| M5 | **Gate 4: pilot complete, go/no-go** (R3) | 14 Mar 2027 | Commercialise, keep as portfolio, or stop |

## 6. Budget

Cash ceiling **USD 300 (about ₹26,000)**, split about USD 50 for phases 1–2, USD 200 for phases 3–4 and USD 50 contingency (doc 01). Spending past 80% of any phase budget needs a written change request. Provider dashboards get hard spend limits: OpenAI/AssemblyAI USD 20 a month and Google Cloud budget alerts at USD 10 and USD 25.

## 7. Assumptions and constraints

**Constraints:** one developer; about 20 hours a week; free or low-cost tiers; academic deadline; English only; no paid users before Vercel Pro and the DPDP-ready privacy notice are in place.

**Assumptions:** see A-01 to A-06 in the Overview. The most critical are your available hours and the submission date.

## 8. Key risks

Transcription accuracy, hallucinated tasks, provider changes, solo capacity, and market saturation. Owners and responses are in doc 12.

## 9. Authority and governance

- The **project owner** approves scope, schedule and budget changes within this charter. Changes that move a gate date by more than 1 week, or the budget by more than USD 50, are logged as formal change requests (doc 11).
- The **academic supervisor** approves any change to the academic deliverables (O-1 to O-7) and signs off Gate 2.
- **Claude Code** has no decision authority. It acts only through tasks and pull requests the owner creates and reviews.
- **Gate reviews** use the checklists in doc 11. Each gate ends with a written go/no-go note added to `docs/decisions.md`.

## 10. Approval

| Role | Name | Decision | Date |
| --- | --- | --- | --- |
| Sponsor / project manager | | Approve / revise | |
| Academic supervisor | | Approve / revise | |
