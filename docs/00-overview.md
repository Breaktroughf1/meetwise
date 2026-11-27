# MeetWise — Project Initiation & Planning Pack

Version 2.0 (as-built update) · 22 Nov 2026 · Complete technical & product documentation pack for MeetWise.

> **Current Implementation Status (22 Nov 2026 — `develop` branch):**  
> Milestones **M1–M8** of the post-beta roadmap AND the **100% Offline Air-Gapped Local AI Engine** (`Ollama` + `Faster-Whisper` + `nomic-embed-text`), **Video Meeting Uploads** (`MP4`, `WebM`, `MOV`, `MKV`), **Interactive Click-to-Seek Media Player** (HTTP 206 byte-range streaming + karaoke transcript sync), **Issue Tracker Task Exports** (GitHub Issues, Linear, Jira), **Personalized Follow-Up Email Drafter**, **Meeting Domain Templates & Series Continuity**, and a **15-file Dummy Test Kit (`test-kit/`)** are implemented and verified.

## Overview

MeetWise turns a meeting recording or transcript into a reviewed set of notes: summary, decisions and action items with owners and deadlines. Every item is backed by a quoted line from the transcript.

**Framing used throughout**

- **Academic MVP with a startup path.** The first release meets the final-year project brief (upload, transcribe, summarise, extract, review, export, evaluate). Every document is written so the same codebase can grow into a commercial product.
- **Solo developer + Claude Code.** One person (you) is the project manager, product owner, architect and QA lead. Claude Code is the main implementation tool, working under the rules in `CLAUDE.md`.
- **About 18 weeks.** 17 build weeks plus a planning week (10 Nov 2026 – 14 Mar 2027). Demo build 14 Nov 2026 (CR-001), MVP by 13 Dec 2026, academic release by 10 Jan 2027, V1 beta by 21 Feb 2027, pilot and go/no-go by 14 Mar 2027.
- **Source brief.** *MeetWise — Project Development Guide* (12 pages), refined with market, pricing and regulatory research done on 10 Nov 2026.

**Changes from the original guide**

| Guide said | This pack says | Why |
| --- | --- | --- |
| Whisper API for speech-to-text | Use a provider-neutral transcription interface. Primary: AssemblyAI Universal (batch). Fallback: OpenAI gpt-transcribe or local faster-whisper. | OpenAI announced on 26 Aug 2026 that whisper-1, gpt-4o-transcribe and gpt-4o-mini-transcribe shut down on **26 Feb 2027**, inside our timeline. |
| Gemini API (any tier) | Gemini 2.5 Flash on the **paid** tier for any real meeting content; free tier only for synthetic test data | Google's pricing page says free-tier content is used to improve its products. |
| 4-week plan | 4-week MVP inside an 18-week plan with hardening, evaluation, V1 and a pilot (plus the 14 Nov demo build) | Chosen timeline (3+ months) and the startup path |
| Privacy section (general) | Design for India's DPDP Act 2023 and DPDP Rules 2025 now; 18+ only at signup | Main DPDP obligations apply from 13 May 2027. Under-18 users need verifiable parental consent. |
| Vercel free tier for deployment | Vercel Hobby only for the academic phase; Pro before any paid users | Vercel's Hobby plan is restricted to personal, non-commercial use. |

**How to use this pack**

1. Read docs 01–05 once to agree on *why* and *what*. Approve the Charter (02).
2. Use docs 06–08 as the build contract. The PRD's requirement IDs (e.g. `ING-03`) are referenced by the FSD, the Technical Design, the tests and the Claude Code backlog.
3. Run the project from docs 09–15: scope, master plan, risks, quality, tests and privacy.
4. Start development from doc 16 and the demo plan.

## Document index

| # | Document | Answers | Group |
| --- | --- | --- | --- |
| 01 | [Business Case & Feasibility](01-business-case.md) | Is MeetWise worth building, and is it feasible? | Strategy |
| 02 | [Project Charter](02-project-charter.md) | What is authorised: goals, budget, milestones, authority | Strategy |
| 03 | [Stakeholder Register](03-stakeholder-register.md) | Who is affected, and how do we keep them informed? | Strategy |
| 04 | [MRD](04-mrd.md) | What does the market need, and who are we up against? | Market |
| 05 | [Product Vision & Strategy](05-product-vision-strategy.md) | Where is the product going, and how will we win? | Product |
| 06 | [PRD](06-prd.md) | What must the product do (requirement IDs)? | Product |
| 07 | [FSD](07-fsd.md) | Exactly how each screen and rule behaves | Product |
| 08 | [Technical Design](08-technical-design.md) | How it is built: architecture, data, API, LLM pipeline | Engineering |
| 09 | [Scope Statement & WBS](09-scope-statement-wbs.md) | What is in and out, plus the work breakdown structure | Management |
| 10 | [SOW](10-sow.md) | The work agreement: deliverables, acceptance, responsibilities | Management |
| 11 | [Project Management Plan](11-project-management-plan.md) | How the project runs: schedule, sprints, cost, change | Management |
| 12 | [Risk Register](12-risk-register.md) | What could go wrong, and the planned response | Management |
| 13 | [Quality Management Plan](13-quality-management-plan.md) | How quality is defined, built in and checked | Quality |
| 14 | [Test & AI Evaluation](14-test-and-ai-evaluation.md) | How software and AI output are tested and scored | Quality |
| 15 | [Security, Privacy & RAI](15-security-privacy-rai.md) | How data, users and the AI are protected | Quality |
| 16 | [Claude Code Kickoff](16-claude-code-kickoff.md) | How to build with Claude Code | Delivery |
| 17 | [Roadmap after the beta (M1–M8)](17-roadmap-post-beta.md) | Post-beta milestones and current completion status | Delivery |
| — | [Decision Log](decisions.md) | Architectural, AI, and product decisions (`AIR-01`, `FEAT-01`, `PLAN-01`, …) | Governance |
| — | [End-to-End Test Plan](../test-kit/TEST-PLAN.md) | 15-file dummy test kit and full manual QA checklist | Quality |

## Baseline decisions, assumptions and sign-off

**Decisions** (change only through the change process in doc 11; log in `decisions.md`)

| ID | Decision | Rationale | Where detailed |
| --- | --- | --- | --- |
| D-01 | Upload-first product; no live meeting bot in MVP or V1 | Works with any platform, in-person meetings and phone recordings; avoids bot-consent friction | 05, 09 |
| D-02 | React + Vite + Tailwind frontend; Python FastAPI backend | Matches the guide; well documented; Claude Code handles both well | 08 |
| D-03 | Supabase for Postgres, Auth, Storage, with Row Level Security on every table | One managed service covers auth, data and files; RLS gives database-level isolation | 08, 15 |
| D-04 | Transcription behind a `TranscriptionProvider` interface; AssemblyAI primary | whisper-1 shuts down 26 Feb 2027; AssemblyAI gives timestamps and low-cost speaker labels | 08 |
| D-05 | Gemini 2.5 Flash (paid tier) behind an `LLMProvider` interface, JSON-schema structured output validated by Pydantic | Low cost; native Pydantic schema support; content not used for training on the paid tier | 08 |
| D-06 | Evidence-required extraction: no decision or task is stored without a transcript quote; unknown owner or date = `null` + `needs_review` | Core trust promise; enforced in code, not just in the prompt | 06, 08, 14 |
| D-07 | Background jobs: a durable Postgres `jobs` table with an in-process worker loop for the MVP, split into a separate worker service in V1 (no Redis). Demo: BackgroundTasks (DD-01) | Simple now, upgradeable later | 08 |
| D-08 | 18+ users only until parental-consent flows exist | DPDP Rules require verifiable parental consent for children's data | 15 |
| D-09 | Monorepo, trunk-based development, every change through a PR reviewed by you, with CI tests | Claude Code writes the code; you remain the accountable reviewer | 13, 16 |

**Key assumptions**

- A-01: You can spend about 20 hours a week for 18 weeks (about 360 hours); demo week needs ~35 focused hours.
- A-02: Your institution's submission date is on or after 10 Jan 2027. *Open question: confirm the actual date and any required format.*
- A-03: A faculty guide or supervisor reviews milestones and signs off the academic release.
- A-04: English (including Indian-accented English) is the only supported language until V1; Hinglish is tested but not promised.
- A-05: Cash budget of about USD 300 (about ₹26,000) for the whole project, excluding your existing Claude plan.
- A-06: Provider prices are as checked on 10 Nov 2026 and may change; re-check before each phase.

**Document control**

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 10 Nov 2026 | Initial baseline from the MeetWise guide plus research |
| 1.1 | 10 Nov 2026 | CR-001: demo build on 14 Nov added (shipped as `v0.1.0-beta.1`) |
| 2.0 | 22 Nov 2026 | As-built update: M1–M8 complete, 100% offline air-gapped GPU engine (`Ollama` + `Faster-Whisper`), video upload, click-to-seek media player, task exports, follow-up drafter, domain templates, demo artifacts removed, `test-kit/` added |

## Sources

Checked 10 Nov 2026. Figures from third-party aggregators are labelled as such where used.

- [OpenAI API deprecations](https://developers.openai.com/api/docs/deprecations) — transcription model shutdown dates
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) — model prices and free-tier data use
- [Supabase pricing](https://supabase.com/pricing) — free and Pro plan limits
- [Render pricing](https://render.com/pricing) — free and paid instance plans
- [Vercel fair use guidelines](https://vercel.com/docs/limits/fair-use-guidelines) — Hobby non-commercial rule
- [Grand View Research: AI Meeting Assistant Market](https://www.marketresearch.com/Grand-View-Research-v4060/AI-Meeting-Assistant-44621361/) — market size
- [Stork.ai: Otter.ai alternatives, priced (checked Oct–Nov 2026)](https://www.stork.ai/blog/otter-ai-alternatives-2026) — competitor plans (aggregator)
- [Mondaq / HSA Advocates: DPDP Rules 2025 analysis](https://www.mondaq.com/india/data-protection/1708434/operationalising-indias-data-protection-regime-analysing-the-newly-notified-dpdp-rules-2025) — DPDP timeline
- [AZB & Partners: DPDP phased rollout](https://www.azbpartners.com/?p=87799) — DPDP commencement
- [AISHE 2021-22 report (Ministry of Education)](https://education.gov.in/sites/upload_files/mhrd/files/statistics-new/AISHE%20Book_2021-22_4.pdf) — India higher-education enrolment
- [AssemblyAI pricing breakdown (Activepieces, checked 31 Oct 2026)](https://www.activepieces.com/blog/assemblyai-pricing-2026-rates-and-add-on-costs) — speech-to-text rates (aggregator)
- [Gemini structured outputs](https://ai.google.dev/gemini-api/docs/json-mode?lang=node) — JSON Schema and Pydantic support
