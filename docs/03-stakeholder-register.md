# 03 · Stakeholder Register & Communication Plan

> Snapshot of the planning pack, 10 Nov 2026.

Fourteen stakeholder groups are identified. The supervisor and the examiners decide the academic outcome, and pilot users decide the commercial one. Meeting participants who never sign up have the most at stake in privacy, so the design protects them by default.

## 1. Stakeholder register

| ID | Stakeholder | Role / interest in MeetWise | Influence | Interest | Key expectations | Engagement strategy |
| --- | --- | --- | --- | --- | --- | --- |
| SH-01 | Project owner (you) | Sponsor, PM, product owner, architect, reviewer | High | High | Graded project, portfolio piece, startup evidence | Manage closely (self-discipline: weekly plan and review) |
| SH-02 | Academic supervisor | Approves academic scope and Gate 2 | High | Medium | Sound method, honest evaluation, on-time submission | Manage closely: weekly status note, gate reviews |
| SH-03 | Evaluation panel / external examiner | Grades the project | High | Low | Clear demo, architecture, results, limitations | Keep satisfied: polished demo script and report |
| SH-04 | Department / institution | Rules on ethics, data, plagiarism, AI-tool use | High | Low | Policy compliance; AI-assistance disclosed | Keep satisfied: confirm the AI-use policy in week 1 |
| SH-05 | Student project groups (pilot users) | Primary target users | Low | High | Fast, accurate, free or cheap notes; easy sharing | Keep informed and co-design: interviews, pilot, feedback form |
| SH-06 | Small team leads, club and committee secretaries | Secondary target users | Low | High | Reliable minutes, task follow-up, exports | Keep informed: pilot cohort 2 |
| SH-07 | Meeting participants (recorded, not users) | Data principals whose voices and names are processed | Low | High (privacy) | Consent, no misuse, deletion | Protect by design: consent attestation, retention limits, deletion (doc 15) |
| SH-08 | Test-data contributors | Record or donate sample meetings | Low | Medium | Their data is used only as agreed | Written consent form; synthetic data preferred |
| SH-09 | AI providers (Google Gemini, AssemblyAI, OpenAI fallback) | Supply speech-to-text and LLM | Medium | Low | Terms followed; bills paid | Monitor: deprecation pages and pricing each phase |
| SH-10 | Hosting providers (Supabase, Render, Vercel) | Supply database, auth, storage, hosting | Medium | Low | Fair use; plan rules (e.g. Vercel Hobby non-commercial) | Monitor: usage dashboards, plan limits |
| SH-11 | Anthropic (Claude Code) | Supplies the AI coding assistant | Medium | Low | Usage within plan terms | Monitor: plan limits; document usage for the report |
| SH-12 | Data Protection Board of India | Enforces the DPDP Act and Rules | High | Low | Lawful processing; breach reporting | Keep satisfied: DPDP-ready design before paid launch |
| SH-13 | Incubation cell / potential investors | Possible support after Gate 4 | Medium | Medium | Traction evidence; credible roadmap | Keep informed from Gate 3: one-page update |
| SH-14 | Peers and usability testers | Early feedback | Low | High | Their time is respected | Keep informed: short sessions, share results |

**Stakeholder map (influence vs interest)**

| | Low interest | High interest |
| --- | --- | --- |
| **High influence** | *Keep satisfied:* SH-03, SH-04, SH-12 | *Manage closely:* SH-01, SH-02 |
| **Low/medium influence** | *Monitor:* SH-09, SH-10, SH-11 | *Keep informed:* SH-05, SH-06, SH-07, SH-08, SH-13, SH-14 |

## 2. Responsibility matrix (RACI)

R = does the work, A = accountable (one per row), C = consulted, I = informed.

| Deliverable / decision | Project owner | Supervisor | Claude Code | Pilot users | Panel |
| --- | --- | --- | --- | --- | --- |
| Charter and planning pack | A, R | C | C (drafting help) | | I |
| Requirements (PRD, FSD) | A, R | C | C | C (interviews) | |
| Architecture and design | A, R | C | R (drafts, ADRs) | | |
| Source code | A | | R | | |
| Code review and merge | A, R | | C (self-review) | | |
| Tests and CI | A | | R | | |
| AI evaluation (gold set, scoring) | A, R | C | C (scripts) | | I |
| Privacy and security controls | A, R | C | R | I | |
| Academic report and demo | A, R | C | C (editing help) | | I |
| Pilot operations and feedback | A, R | I | | C | |
| Gate go/no-go decisions | A | C (Gate 2: approves) | | C (Gate 4 data) | |

## 3. Communication plan

| What | Audience | Channel | Frequency / timing | Owner | Content |
| --- | --- | --- | --- | --- | --- |
| Demo (CR-001) | SH-02 (and whoever requested it) | Live demo + backup video | 14 Nov 2026 | SH-01 | Demo script in the demo plan |
| Weekly status note | SH-02 | Email or shared doc | Every Friday | SH-01 | Done, next, risks, decisions needed (≤ 1 page) |
| Sprint review demo | SH-02 (optional), SH-14 | Recorded video plus live link | Every second Sunday (end of sprint) | SH-01 | What shipped; demo against acceptance criteria |
| Gate review | SH-02 (Gates 1–2), self (Gates 3–4) | Meeting plus written note | 13 Dec, 10 Jan, 21 Feb, 14 Mar | SH-01 | Gate checklist, metrics, go/no-go |
| Decision log and changelog | All internal | `docs/decisions.md` and `CHANGELOG.md` in the repo | Every merged PR or decision | SH-01 | What changed and why |
| User interviews | SH-05, SH-06 | 20-minute call | 8 interviews in Sprints 1–2 | SH-01 | Problem validation (script in doc 04) |
| Pilot onboarding | SH-05, SH-06 | Email plus a WhatsApp community | At pilot start (22 Feb 2027) | SH-01 | How to use it, privacy notice, consent rules, support contact |
| Pilot feedback | SH-05, SH-06 | In-app feedback button plus weekly 3-question form | Weekly during the pilot | SH-01 | Usefulness, accuracy, willingness to pay |
| Privacy and incident notices | Affected users, SH-12 if required | Email; Data Protection Board portal | Within the times in doc 15 | SH-01 | What happened, impact, actions |
| Final results | SH-03, SH-13 | Report, demo, one-pager | 10 Jan 2027; 14 Mar 2027 | SH-01 | Results, limitations, next steps |

## 4. Engagement checks

- [ ] Supervisor named and weekly cadence agreed (by 15 Nov 2026)
- [ ] Institution's AI-tool and data-ethics policy confirmed (by 22 Nov 2026)
- [ ] Eight interviewees booked (by 29 Nov 2026)
- [ ] Test-data consent form drafted (by 29 Nov 2026)
- [ ] Pilot cohort of at least 30 users recruited (by 21 Feb 2027)
