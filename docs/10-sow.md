# 10 · Statement of Work (SOW)

> Snapshot of the planning pack, 10 Nov 2026.

This SOW sets out what will be delivered, when, to what standard, and how acceptance works. It is written between the project owner (as delivery lead) and the academic supervisor (as reviewer). It can also serve as the brief if a freelancer or co-founder joins later.

## 1. Background

MeetWise converts meeting recordings and transcripts into evidence-backed notes and tasks. The business case (doc 01) approved a phased 18-week build with a USD 300 cash ceiling.

## 2. Objectives

Show a demo build on 14 Nov 2026 (CR-001). Deliver a deployed, evaluated MVP and academic package by 10 Jan 2027. Then deliver a V1 beta and a 30+ user pilot, with a go/no-go recommendation by 14 Mar 2027 (Charter objectives O-0 to O-8).

## 3. Scope of work

The work covers WP1–WP8 of the WBS (doc 09): planning and control; discovery and design; platform foundation; ingestion and transcription; AI analysis; product features; quality and evaluation; delivery and pilot. Out-of-scope items are listed in doc 09, section 4.

## 4. Period and place of performance

- **Period:** 10 Nov 2026 – 14 Mar 2027 (planning and demo week 10–15 Nov; build from 16 Nov).
- **Working pattern:** about 20 hours a week (demo week: ~35 hours); 2-week sprints from Monday to the second Sunday.
- **Place:** remote. Code in the private GitHub repository `Breaktroughf1/meetwise`; hosting on Vercel, Render and Supabase.

## 5. Deliverables and schedule

| # | Deliverable (doc 09 ID) | Due | Format |
| --- | --- | --- | --- |
| 0 | Demo build (DL-00) | 14 Nov 2026 | Live demo (deployed or localhost); backup video; tag `v0.0.1-demo` |
| 1 | Planning pack (DL-01) | 15 Nov 2026 | Claude doc; Markdown copy in `docs/` |
| 2 | Provider spike report (DL-02) + deployed skeleton with CI (DL-03) | 29 Nov 2026 | Markdown report; live URL |
| 3 | MVP application (DL-04) + test suite (DL-05) | 13 Dec 2026 | Live URL; tag `v0.1.0`; CI report |
| 4 | Gold dataset (DL-06) + evaluation report (DL-07) | 3 Jan 2027 | `eval/` folder; report PDF |
| 5 | Academic release (DL-08) + security review (DL-10) | 10 Jan 2027 | Tag `v0.2.0`; checklist |
| 6 | Academic submission package (DL-09) | 10 Jan 2027 (or institutional date) | Report, slides, video, repo link |
| 7 | V1 beta (DL-11) | 21 Feb 2027 | Tag `v0.3.0`; live URL |
| 8 | Pilot results (DL-12) + go/no-go (DL-13) | 14 Mar 2027 | Report |
| 9 | Closure report (DL-14) | 14 Mar 2027 | Report |

## 6. Acceptance process

1. The delivery lead submits the deliverable with its acceptance checklist (doc 09, section 2) and evidence: test report, demo video or metrics.
2. The reviewer (supervisor for academic deliverables; owner for the rest) responds within **5 working days**: *Accepted*, or *Rejected* with specific defects.
3. Defects are fixed and resubmitted within 5 working days. Two rejections of the same deliverable trigger a gate review.
4. If there is no response in 5 working days, the deliverable counts as provisionally accepted and is confirmed at the next gate.

## 7. Roles and responsibilities

| Party | Responsibilities |
| --- | --- |
| Delivery lead (project owner) | Plan and execute all work packages; write specs; direct Claude Code; review and merge all code; test; evaluate; report weekly; manage risk, budget and providers |
| Reviewer (academic supervisor) | Review weekly notes; attend Gate 1 and Gate 2 reviews; accept academic deliverables; advise on method and ethics |
| Claude Code (tool) | Generate code, tests and docs only within tasks defined by the delivery lead; never merges to `main` without human review; follows `CLAUDE.md` |
| Pilot users | Use the product; give feedback; follow consent rules for recordings |

## 8. Resources, tools and dependencies

- **Accounts:** GitHub, Vercel, Render, Supabase, AssemblyAI, Google AI Studio / Cloud billing, OpenAI (fallback), Sentry, domain registrar.
- **Tools:** Claude Code, VS Code, Docker Desktop (Supabase local stack), Node 22 LTS, Python 3.12, uv, pnpm, Playwright.
- **External dependencies:** provider availability and pricing; the institution's submission rules; test-data contributors' consent.

## 9. Standards

OWASP ASVS Level 1 (security), WCAG 2.2 AA (accessibility), PEP 8 enforced by ruff plus mypy (Python), ESLint and Prettier (TypeScript), Conventional Commits, semantic versioning, and the DPDP-aligned privacy practices in doc 15.

## 10. Budget

Cash ceiling USD 300 (about ₹26,000), by phase as in doc 01. No staff costs: effort is the owner's (about 360 hours). Provider spend limits are set in each dashboard (Charter section 6).

## 11. Change management and reporting

Changes follow the change-control process in doc 11 (CR-001 is the first). Reporting: a weekly status note every Friday, a sprint review every second Sunday, and gate reviews on 13 Dec, 10 Jan, 21 Feb and 14 Mar.

## 12. Intellectual property, integrity and confidentiality

- The project owner holds all rights in the code and documents, subject to the institution's IP policy (confirm in week 1).
- **AI assistance is disclosed** in the academic report: which parts Claude Code generated, how output was reviewed, and how evaluation was kept independent.
- Third-party licences are checked in CI (no GPL code in the proprietary build unless the decision is documented).
- Real meeting recordings used for testing remain confidential. They are used only under signed consent and deleted after evaluation unless contributors agree otherwise.

## 13. Sign-off

| Role | Name | Signature | Date |
| --- | --- | --- | --- |
| Delivery lead | | | |
| Reviewer | | | |
