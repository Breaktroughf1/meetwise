# 01 · Business Case & Feasibility Study

> Snapshot of the planning pack, 10 Nov 2026.

**Recommendation: proceed with Option C**, a phased 18-week build with go/no-go gates. It meets the academic brief by 10 Jan 2027 for about USD 50 in cash. It then tests commercial demand by 14 Mar 2027 for about USD 250 more. Each AI-processed meeting hour costs about USD 0.20 (about ₹18), so a ₹149–399 monthly plan can carry healthy margins.

## 1. Problem statement

Meetings produce decisions and tasks, but they are scattered through talk. People forget who agreed to what, notes are taken unevenly, and replaying a 60-minute recording costs another hour. Student project groups, small teams and committees are hit hardest. They rarely have a dedicated note-taker, and they often meet in person, on WhatsApp calls or on free video plans where built-in AI notes are not available.

Most existing AI note-takers solve this by sending a bot into Zoom, Meet or Teams calls. That leaves three gaps MeetWise targets:

1. **Platform gap.** In-person meetings, phone recordings and voice notes are not covered by meeting bots. Built-in assistants such as Zoom's AI Companion need paid plans.
2. **Trust gap.** Generic summaries can invent owners or deadlines. Users can't see *why* a task was assigned.
3. **Affordability and compliance gap.** Leading tools are priced in USD per seat, and India's DPDP Act brings new consent and data-handling duties.

## 2. Strategic fit

| Objective | How MeetWise contributes |
| --- | --- |
| Academic: complete a full-stack LLM final-year project | Covers frontend, backend, database, speech AI, LLM engineering, security and a quantitative evaluation |
| Career: build a strong portfolio | A deployed product with a public repo, an evaluation report and real pilot users |
| Entrepreneurial: test a startup idea cheaply | A phased plan with explicit demand tests and a go/no-go gate, before any large commitment |
| Skills: learn AI-assisted engineering | Claude Code is used under a documented workflow (doc 16), which is itself a reportable method |

## 3. Options considered

| Option | Description | Cost (cash) | Meets academic brief | Tests startup path | Verdict |
| --- | --- | --- | --- | --- | --- |
| A. Do nothing / use existing tools | Use Otter, Fathom or Zoom's assistant | ₹0–1,500/month | No | No | Rejected |
| B. Guide-only build | The guide's 4-week MVP, then stop | ~USD 50 | Yes | No | Fallback if time is short |
| **C. Phased build with gates** | 4-week MVP inside an 18-week plan: hardening, evaluation, V1 beta, pilot | **~USD 300** | **Yes** | **Yes** | **Recommended** |
| D. Full commercial product | Adds a live meeting bot, calendar, CRM and Jira integrations, mobile app | USD 2,000+ and 9+ months | Late | Yes | Rejected: too large for a solo builder |

## 4. Costs

**4.1 Unit cost per meeting hour** (assumptions: 60 min ≈ 9,000 words ≈ 12,000 tokens; 3 LLM passes; prices as checked 10 Nov 2026)

| Component | Basis | USD per audio hour |
| --- | --- | --- |
| Transcription: AssemblyAI Universal-2 batch | $0.15/hr base ([aggregator check](https://www.activepieces.com/blog/assemblyai-pricing-2026-rates-and-add-on-costs)) | 0.15 |
| Speaker labels add-on | +$0.02/hr | 0.02 |
| LLM: Gemini 2.5 Flash, paid tier | ~31k input tokens × $0.30/M + ~8k output tokens × $2.50/M ([pricing](https://ai.google.dev/gemini-api/docs/pricing)) | 0.03 |
| Storage and egress | Under 60 MB of audio per hour, deleted after 30 days by default | ~0.00 |
| **Total** | Plan with a 50% safety margin: **USD 0.30** | **0.20 (≈ ₹18 at ₹88/USD)** |

**4.2 Project cash budget**

| Phase (dates) | Items | USD |
| --- | --- | --- |
| 1–2: MVP and academic release (16 Nov 2026 – 10 Jan 2027) | Free tiers of Supabase, Render, Vercel Hobby; ~55 audio-hours of dev and evaluation runs; LLM prompt iteration; domain name | ~50 |
| 3–4: V1 beta and pilot (11 Jan – 14 Mar 2027) | Supabase Pro $25/mo and Render paid web + worker ~$14/mo for 2 months; Vercel Pro $20 for 1 month; pilot usage ~150 audio-hours; abuse buffer | ~200 |
| Contingency (20%) | Price changes, re-runs | ~50 |
| **Total** | Excludes your existing Claude plan and laptop | **~300 (≈ ₹26,000)** |

**4.3 Effort.** About 360 hours (20 hours a week × 18 weeks), solo. Claude Code writes most of the code. Your time goes to specification, review, testing, evaluation and pilot work.

## 5. Benefits

**For users** (to be measured in the pilot; these are hypotheses, not findings)

- Note-writing time for a 60-minute meeting drops from an assumed ~30 minutes to under 10 minutes of review.
- Fewer dropped tasks, because every action item has an owner field, a due date and a status.
- Trust, because every decision and task links to the transcript line that supports it.

**For the project owner**

- Academic: a complete, evaluated system with quantified results (WER, precision/recall/F1).
- Portfolio: a deployed product and an open evaluation dataset.
- Commercial: evidence (activation, retention, willingness to pay) for a go/no-go decision.

**Illustrative revenue scenarios** (12 months after a March 2027 launch; average revenue per paying user ₹250/month; cost ₹108/month for 6 audio-hours)

| Scenario | Paying users | Monthly revenue | Monthly AI cost | Gross margin before fixed costs |
| --- | --- | --- | --- | --- |
| Conservative | 50 | ₹12,500 | ₹5,400 | 57% |
| Base | 200 | ₹50,000 | ₹21,600 | 57% |
| Optimistic | 1,000 | ₹2,50,000 | ₹1,08,000 | 57% |

At about ₹5,000 a month of fixed hosting, break-even needs about **37 paying users** (₹5,000 ÷ (₹250 − ₹108 − ~₹5 payment fees)).

## 6. Feasibility study

| Dimension | Rating | Evidence | Main conditions |
| --- | --- | --- | --- |
| Technical | **High** | Mature hosted APIs exist for every step. Gemini supports JSON-Schema structured output from Pydantic models ([docs](https://ai.google.dev/gemini-api/docs/json-mode?lang=node)). Supabase supplies auth, Postgres with RLS, and storage. | Validate Indian-accent accuracy early. Long meetings need chunking. Render's free instance (512 MB) may be too small for audio work, so audio goes straight to the provider. |
| Economic | **High** | About USD 0.20 per meeting hour; total project cash about USD 300 | Re-check prices each phase. Cap per-user minutes. |
| Operational | **Medium** | Solo builder with Claude Code; managed services reduce operations work | Single point of failure (you). Mitigated by documentation, CI and a strict scope. |
| Legal and compliance | **Medium** | DPDP Rules notified 13 Nov 2025; main obligations apply from 13 May 2027 ([AZB](https://www.azbpartners.com/?p=87799)). Gemini's free tier uses content to improve products. Vercel Hobby is non-commercial only. | Consent attestation at upload; 18+ only; paid AI tiers for real data; privacy notice; deletion controls (doc 15) |
| Schedule | **Medium-High** | The guide's MVP scope fits 4 weeks (a reduced demo build fits 4 days, CR-001); the plan adds 14 weeks for quality, V1 and pilot | Confirm the academic deadline (A-02). Freeze scope at each gate. |
| Market | **Medium** | Grand View Research estimates USD 3.47 B in 2025, growing to USD 21.48 B by 2033 ([source](https://www.marketresearch.com/Grand-View-Research-v4060/AI-Meeting-Assistant-44621361/)). The market is crowded and has strong free tiers. | Win a niche (upload-first, evidence-backed, India-priced), or treat the commercial path as optional |

## 7. Key risks (summary)

The top five are transcription accuracy on real-world audio, LLM hallucinated tasks, provider price or model changes (whisper-1's shutdown is an example), solo-builder capacity, and a crowded market with generous free plans. The full register with responses is in doc 12.

## 8. Decision and next steps

1. Approve Option C and the USD 300 cash ceiling in the Charter (doc 02).
2. Confirm the academic submission date and supervisor (open question A-02).
3. Build the demo (14 Nov), then start Sprint 1 on 16 Nov 2026.
4. Gate 1 (13 Dec 2026): MVP passes the acceptance checklist, or fall back to Option B scope.
