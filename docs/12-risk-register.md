# 12 · Risk Management Plan & Risk Register

> Snapshot of the planning pack, 10 Nov 2026. Demo-week risks are in `docs/demo/00-mvp-demo-plan.md` §6 (R-20 below).

Twenty risks are logged. Three score **high** (15 or more): hallucinated tasks, solo capacity and — since CR-001 — the 4-day demo deadline. Five more score 12, led by a crowded market. Provider deprecation has already happened once: OpenAI's whisper-1 shuts down 26 Feb 2027, which is why transcription sits behind an interface. Review this register every Friday; review the top five at every gate.

## 1. Risk management approach

- **Scales:** probability (P) and impact (I) from 1 (very low) to 5 (very high). **Score = P × I.** High ≥ 15, medium 8–14, low ≤ 7.
- **Impact anchors:** 5 = a gate missed by more than 2 weeks, a data breach, or academic failure; 3 = a sprint goal missed or a USD 50 overrun; 1 = under a day of rework.
- **Responses:** avoid, mitigate, transfer, accept (risks); exploit or enhance (opportunities).
- **Ownership:** the project owner owns every risk (solo project). "Trigger" is the early-warning sign that starts the contingency plan.
- **Cadence:** weekly status note (top 3 with trend), gate reviews (full register), and a new entry whenever a change request is raised.

## 2. Risk register

| ID | Risk (cause → event → effect) | Category | P | I | Score | Response | Actions | Trigger / contingency | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-20 | 4-day demo deadline (CR-001) → features incomplete or broken live → poor first impression | Schedule | 4 | 4 | **16** | Mitigate | Strict demo scope; daily end-of-day checks; cut order (deploy → delete → cards → audio); pre-processed meeting; backup video | End of Day 2 without upload → notes JSON → transcript-only demo | Open |
| R-02 | LLM output conversational ambiguity → invented owners, dates or decisions → users stop trusting the notes | AI quality | 3 | 5 | **15** | Mitigate | Evidence required; code-side evidence match and owner check; null + needs_review; faithfulness tests; prompt versioning | Unsupported items > 5% on the gold set → tighten prompt, add few-shot negatives, raise review flags | Open |
| R-04 | Solo builder; exams, illness or other coursework → capacity drops → gates slip | Resource | 3 | 5 | **15** | Mitigate | 20 h/week plan with holiday buffer; MoSCoW; Claude Code for routine code; scope-cut ladder (Should → later) | Two sprints below 80% of plan → cut R2 scope; Gate 1 failure → Option B | Open |
| R-11 | Strong free tiers (Fathom, tl;dv) and bundled assistants → low willingness to pay → "no-go" at Gate 4 | Market | 4 | 3 | 12 | Accept (academic value stands) + mitigate | Niche positioning; 8 interviews early; pricing tests; pivot options (committee minutes, interviews) | < 6 of 8 interviews confirm the problem → re-segment before V1 | Open |
| R-01 | Indian accents, noise and overlapping speech → high WER → poor notes | AI quality | 3 | 4 | 12 | Mitigate | Spike with accented samples; word hints; transcript editing; transcript-upload fallback; provider swap ready | Spike WER > 20% → test gpt-transcribe; noisy-audio guidance in the UI | Open |
| R-05 | Providers change prices or retire models (whisper-1 shutdown 26 Feb 2027) → forced rework or higher cost | Vendor | 4 | 3 | 12 | Mitigate | Provider interfaces; model names in config; check deprecation and pricing pages at each gate; fallback implemented by R1 | Any deprecation notice for a model in use → switch within 1 sprint | Occurred (whisper-1) |
| R-09 | Users upload meetings without participants' consent → complaints, legal exposure | Legal / ethics | 3 | 4 | 12 | Mitigate + transfer | Consent attestation (ING-06); terms make the uploader responsible; easy deletion; grievance contact | Any complaint → suspend the meeting within 24 h; review the flow | Open |
| R-07 | RLS gap or API bug → one user sees another's meetings → privacy breach | Security | 2 | 5 | 10 | Avoid / mitigate | RLS on every table; API runs queries as `authenticated`; 404 for foreign IDs; automated cross-user tests in CI | Any failing cross-user test blocks release; breach plan (doc 15) | Open |
| R-14 | Submission date earlier than assumed, or a required format → rushed or invalid submission | Schedule | 2 | 5 | 10 | Avoid | Confirm date and template by 22 Nov 2026; keep the report outline from S2 | Date before 10 Jan → move S4 work into S3; defer HIS-03 and STT-05 | Open |
| R-12 | AI-generated code has subtle bugs, insecure patterns or licence issues | Technical | 3 | 3 | 9 | Mitigate | Review every diff; tests first for core logic; CI lint, types, `pip-audit`, `npm audit`, licence check; CLAUDE.md guardrails; `/review` | Bug escape rate > 2 P1 per sprint → stricter review and test-first rule | Open |
| R-15 | Gold set too small or unrepresentative → weak or misleading evaluation claims | Quality | 3 | 3 | 9 | Mitigate | 12 meetings across types, accents and quality; include public corpus samples; two-pass annotation; report confidence limits | Annotator disagreement > 15% → refine the annotation guide | Open |
| R-18 | Too few pilot users or low engagement → inconclusive Gate 4 | Market | 3 | 3 | 9 | Mitigate | Recruit from S6; campus groups and clubs; onboarding sample; weekly nudges | < 20 confirmed by 14 Feb → extend recruitment; pilot +1 week | Monitoring |
| R-06 | Free-tier limits: Supabase pauses after 1 week idle and caps uploads at 50 MB; Render free has 512 MB RAM → outages or failed jobs | Technical | 4 | 2 | 8 | Mitigate | Audio never decoded by the API; weekly CI keep-alive; upgrade before the pilot (budgeted); wake Render before demos | Two pauses or memory errors → upgrade early from contingency | Open |
| R-10 | DPDP obligations (main ones from 13 May 2027) not met at launch → regulatory risk | Legal | 2 | 4 | 8 | Mitigate | DPDP-aligned notice, consent, deletion, grievance, breach plan by R3; 18+ only | Before any paid launch: compliance review against the then-current rules | Monitoring |
| R-16 | Free or training tier of an AI API used with real data by mistake | Privacy | 2 | 4 | 8 | Avoid | Startup config guard (PRV-05); separate dev and prod keys; billing enabled on prod | Guard failure in CI → block deploy | Open |
| R-03 | Long meetings exceed context or time limits → truncated or failed notes | Technical | 2 | 3 | 6 | Mitigate | Chunking with overlap; 60-minute cap (demo 30); long-meeting test cases | 45–60 minute test fails → lower chunk size; extend timeouts | Open |
| R-08 | Text in a transcript tries to override instructions (prompt injection) | Security | 2 | 3 | 6 | Mitigate | Delimited data, system rules, schema-only output, no tool access for the LLM; injection test set (demo transcript includes one) | Any injection test passes through → fix before release | Open |
| R-13 | Abuse or runaway retries → surprise API bills | Cost | 2 | 3 | 6 | Mitigate | Per-user caps; retry limits; provider spend limits; budget alerts | Daily spend > USD 5 → pause processing; investigate | Open |
| R-19 | Background processing restarts mid-job → meetings stuck in *transcribing* | Technical | 3 | 2 | 6 | Mitigate | Demo: Retry button; S1: durable `jobs` table; sweeper re-queues jobs locked > 15 min; idempotent handlers | Stuck job (> 30 min) → manual retry | Open |
| R-17 | Vercel Hobby used after the project turns commercial → terms violation | Legal | 2 | 2 | 4 | Avoid | Upgrade to Pro (budgeted) before any pricing or payments go live | Pricing page goes live → upgrade the same day | Monitoring |

## 3. Opportunities

| ID | Opportunity | Response | Action |
| --- | --- | --- | --- |
| OP-01 | Strong demand for Hinglish and Hindi notes in pilot feedback | Exploit | Add Hinglish to the V2 roadmap; evaluate multilingual speech-to-text |
| OP-02 | Institution's incubation cell offers credits or a grant | Enhance | Prepare a one-page traction update after Gate 3 |
| OP-03 | Faculty want MeetWise for project-review meetings | Exploit | Offer a free "supervisor workspace" pilot |
| OP-04 | Provider startup credits (cloud or AI programmes) | Enhance | Apply after Gate 2 with the evaluation report |
