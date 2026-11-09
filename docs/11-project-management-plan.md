# 11 · Project Management Plan (Master Plan)

> Snapshot of the planning pack, 10 Nov 2026. **CR-001: demo sprint 10–14 Nov** (see `docs/demo/00-mvp-demo-plan.md`) is inserted before S1; S1 now starts by paying down demo debt.

MeetWise runs as a hybrid project: four fixed gates give predictability, and eight 2-week sprints inside them give agility. The plan below covers schedule, cost, change, configuration and reporting. Risk, quality, stakeholders and scope live in their own documents and are linked here.

## 1. Lifecycle and method

- **Phases and gates (predictive):** Demo (14 Nov) → Phase 1 MVP → Gate 1 (13 Dec) → Phase 2 Academic → Gate 2 (10 Jan) → Phase 3 V1 → Gate 3 (21 Feb) → Phase 4 Pilot → Gate 4 (14 Mar).
- **Sprints (adaptive):** 2 weeks, Monday to the second Sunday, with Scrum ceremonies scaled down for a solo builder:
    - *Sprint planning* (Monday, 45 min): pick PRD items, write Claude Code task briefs (doc 16 template), set the sprint goal.
    - *Daily log* (5 min): one line each for done, next and blocked, in `docs/devlog.md` (`/devlog`).
    - *Sprint review* (second Sunday, 30 min): record a demo against acceptance criteria and send it to the supervisor.
    - *Retrospective* (15 min): one thing to keep, one to change, including how Claude Code was used.
- **Backlog:** GitHub Issues plus a Projects board (columns: Backlog, Ready, In progress, Review, Done). Each issue references a PRD ID and has acceptance criteria copied from the PRD.

## 2. Schedule and sprint plan

```mermaid
gantt
    title MeetWise master schedule
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Demo (CR-001)
    Demo sprint            :d0, 2026-11-10, 2026-11-14
    Demo                   :milestone, 2026-11-14, 0d
    section Phase 1 MVP
    S1 foundation + demo debt   :s1, 2026-11-16, 14d
    S2 trusted notes            :s2, 2026-11-30, 14d
    Gate 1 MVP                  :milestone, 2026-12-13, 0d
    section Phase 2 Academic
    S3 hardening + gold set     :s3, 2026-12-14, 14d
    S4 proof + submission       :s4, 2026-12-28, 14d
    Gate 2 academic release     :milestone, 2027-01-10, 0d
    section Phase 3 V1
    S5 workspaces               :s5, 2027-01-11, 14d
    S6 share + search           :s6, 2027-01-25, 14d
    S7 pilot readiness          :s7, 2027-02-08, 14d
    Gate 3 V1 beta              :milestone, 2027-02-21, 0d
    section Phase 4 Pilot
    S8 pilot                    :s8, 2027-02-22, 14d
    Close + decide              :c, 2027-03-08, 7d
    Gate 4 go/no-go             :milestone, 2027-03-14, 0d
```

| Sprint | Dates | Sprint goal | Backlog (PRD IDs) | Exit criteria |
| --- | --- | --- | --- | --- |
| Demo | 10–14 Nov 2026 | Show the core promise | D-01..D-15 (demo plan) | **M0a:** demo DoD |
| S1 | 16–29 Nov 2026 | Foundation hardened; demo debt paid | DD-01..07; CI; AUTH-03; ING-03, 05, 07; STT-05; OPS-03; provider spike; 4 interviews | **M1:** deployed with CI; cross-user tests green |
| S2 | 30 Nov – 13 Dec 2026 | Trusted notes complete | AI-08, AI-11; REV-02, 03, 05; HIS-02; TSK-02; EXP-01 (ReportLab), EXP-03; 4 interviews | **M2 / Gate 1:** PRD section 5 checklist passes |
| S3 | 14–27 Dec 2026 | Hardening and gold dataset | STT-03, 04; REV-06; HIS-03; AUTH-05; PRV-01; accessibility pass; long-meeting tests; annotate 12 meetings | Gold set double-reviewed; zero P1 defects |
| S4 | 28 Dec 2026 – 10 Jan 2027 | Proof and submission | Run evaluation; prompt tuning (max 3 iterations); security review; report, slides, demo video; tag v0.2.0 | **M3 / Gate 2:** O-2 to O-7 met or explained |
| S5 | 11–24 Jan 2027 | Team workspaces | TEAM-01..04; separate worker service; OPS-02; AUTH-06 (if time) | Two-user workspace test passes, RLS included |
| S6 | 25 Jan – 7 Feb 2027 | Share and find | EXP-04; SRCH-01, 02; ENG-02, 03; usability sessions (hypothesis H3) | 5 usability sessions done; search relevance spot-check |
| S7 | 8–21 Feb 2027 | Pilot readiness | ENG-01, 04; ING-08 (if time); privacy notice, terms, grievance contact; load test (20 concurrent jobs); recruit 30–50 pilot users | **M4 / Gate 3:** R2 Musts and Shoulds pass; pilot list ready |
| S8 | 22 Feb – 7 Mar 2027 | Run the pilot | Support; weekly fixes; ENG-05; PRV-03, 04; analytics dashboard | Pilot data collected weekly |
| Close | 8–14 Mar 2027 | Decide | Exit survey; metric analysis; go/no-go; closure report | **M5 / Gate 4** |

**Capacity:** 20 hours a week, about 40 hours a sprint (demo week ~35 hours). S3 and S4 assume about 30 hours each because of the year-end holidays; S4 carries the most deadline risk, so S3 must end with the gold set complete. **Critical path:** schema/RLS → ingestion → transcription → analysis pipeline → review UI → gold-set evaluation → report.

## 3. Cost management

| Item | Baseline |
| --- | --- |
| Cash budget | USD 300 total: about 50 (phases 1–2), about 200 (phases 3–4), about 50 contingency |
| Effort budget | 360 hours (WBS dictionary, doc 09) |
| Tracking | Every Friday: provider dashboards plus `cost_usd` sums from the database, recorded in the status note; hours from the devlog |
| Controls | Hard spend limits in provider consoles; budget alerts at 50% and 80% of each phase budget; usage caps (BR-18) |
| Earned-value lite | Per sprint: planned points vs completed points, and hours planned vs spent. If the ratio (completed ÷ planned) is below 0.8 for two sprints, re-plan at the next sprint planning |

## 4. Procurement and vendor plan

| Vendor | Use | Plan | Expected cost | Exit plan if price or terms change |
| --- | --- | --- | --- | --- |
| Supabase | Database, Auth, Storage | Free → Pro ($25/mo) for the pilot | $0 → $50 | Standard Postgres; migrate with `pg_dump`; auth via any OIDC provider |
| Render | API and worker | Free → paid ($7/mo per instance) | $0 → $28 | Container-ready; move to Railway, Fly.io or a VPS |
| Vercel | Frontend | Hobby → Pro ($20/mo) before commercial use | $0 → $20 | Static build; Netlify or Cloudflare Pages |
| AssemblyAI | Speech-to-text | Pay as you go | ~$15 | `OpenAITranscribeProvider` (gpt-transcribe) or faster-whisper |
| Google Gemini API | LLM | Paid tier | ~$15 | Swap `LLMProvider`; prompts are provider-neutral |
| Sentry | Error tracking | Free | $0 | Logs only |
| Domain | Branding | Annual | ~$12 | — |

Re-check prices and deprecation pages at every gate (risk R-05).

## 5. Change control

1. **Raise:** open a GitHub issue labelled `change-request` using the template: description, reason, affected PRD IDs and deliverables, and impact on hours, dates, cost and risk.
2. **Assess** (within 2 days): estimate the impact; for a solo builder, apply the rule *a new Must displaces an existing item*.
3. **Decide:** the owner decides if the impact is ≤ 1 week and ≤ USD 50. Larger changes, or any change to academic deliverables, need supervisor agreement and are logged in `docs/decisions.md`.
4. **Implement:** update the PRD, scope, plan and this pack's version history; tell affected stakeholders.

**Change log:** CR-001 (10 Nov 2026) — demo build on 14 Nov; demo sprint inserted; demo debt DD-01..07 scheduled into S1.

## 6. Configuration and release management

- **Branching:** trunk-based. Short-lived `feat/<task-id>-slug` branches; PR to `main`; CI must pass; you review every diff (including Claude Code's); squash-merge with a Conventional Commit message. (Demo week: direct commits to `main` are acceptable if PRs slow you down.)
- **Versioning:** SemVer tags: `v0.0.1-demo` (14 Nov), `v0.1.0` (R0), `v0.2.0` (R1), `v0.3.0` (R2), `v0.4.0` (R3). `CHANGELOG.md` is updated at each tag.
- **Database:** every schema change is a Supabase migration file in Git; never edit production through the dashboard. Migrations run in CI against a local stack.
- **Prompts:** versioned files (`analysis-v1.x`); each version change is re-scored on the gold set before merging (from R1).
- **Release checklist:** CI green → migrations applied → environment variables checked → smoke test (sign in, upload a 2-minute sample, export) → tag → changelog → notify stakeholders.
- **Rollback:** Vercel and Render instant rollback to the previous deploy; migrations written to be backward-compatible for one release.

## 7. Monitoring and reporting

**Weekly status note (Friday):**

```markdown
Week N (dates) — Sprint S
Status: Green / Amber / Red     Gate: <next gate, date>
Done: …      Next: …      Blocked / decisions needed: …
Metrics: points done/planned · hours spent · spend to date (USD) · open P1/P2 defects · latest F1 / WER
Top risks: R-xx (trend)
```

**RAG thresholds:** Amber if a sprint misses more than 20% of its points, the budget passes 80% of the phase allocation, or any P1 defect is open more than 3 days. Red if a gate date is at risk by more than 1 week.

## 8. Gate review checklists

| Gate | Must be true to pass | If not |
| --- | --- | --- |
| Demo — 14 Nov 2026 | Demo plan §4 checklist; backup video | Show the backup video and pre-processed meeting |
| G1 — 13 Dec 2026 | PRD section 5 checklist 100%; cross-user tests pass; spend ≤ USD 30; demo recorded | Cut R1/R2 scope; fall back to Option B (academic only) |
| G2 — 10 Jan 2027 | Evaluation report complete; O-2 to O-6 met or variance explained; submission package accepted by supervisor | Submit what is ready; decide whether V1 continues |
| G3 — 21 Feb 2027 | R2 Musts and Shoulds pass; privacy notice live; load test passes; ≥ 30 pilot sign-ups confirmed | Delay the pilot by up to 2 weeks; shrink V1 scope |
| G4 — 14 Mar 2027 | O-8 metrics computed; costs per active user known; exit survey analysed | Decide: **Go** (commercial plan), **Pivot** (new segment or feature), or **Stop** (archive as portfolio) |

## 9. Closure

At M5: archive the repo and docs, export metrics, shut down or downgrade paid services within 7 days of a "stop" decision, delete pilot audio according to retention settings, and write the closure report with lessons learned (DL-14).
