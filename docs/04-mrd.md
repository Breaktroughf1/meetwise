# 04 · Market Requirements Document (MRD)

> Snapshot of the planning pack, 10 Nov 2026.

The AI meeting-assistant market is large and growing fast, but crowded with free tiers. MeetWise's opening is the **upload-first, evidence-backed, India-priced** niche: students, small teams and committees whose meetings happen in person, on phones or on free video plans.

## 1. Market definition and size

**Category:** AI meeting assistants. These tools transcribe meetings and produce summaries, decisions and action items.

| Estimate | Figure | Source |
| --- | --- | --- |
| Global market, 2025 | USD 3.47 B | [Grand View Research](https://www.marketresearch.com/Grand-View-Research-v4060/AI-Meeting-Assistant-44621361/) |
| Global market, 2033 (forecast) | USD 21.48 B; 25.8% CAGR from 2026 to 2033 | Grand View Research |
| Growth, 2024–2029 (forecast) | +USD 3.46 B; 28.2% CAGR | [Technavio](https://www.technavio.com/report/ai-meeting-assistants-market-industry-analysis) |
| Knowledge workers with AI meeting access via existing platforms | ~72% (reported) | [Stealth Agents compilation](https://stealthagents.com/research/ai-meeting-assistant-adoption-statistics-2026), citing Microsoft Work Trend Index 2025 |
| Workers who actively use AI meeting features monthly | 41% (reported) | Same compilation, citing a Gartner survey |
| SMBs using any AI meeting tool | 31% (reported) | Same compilation, citing SMB Group, Q1 2026 |

Analysts disagree on absolute size because they define the category differently. All agree on 25–30% annual growth. The adoption figures come from a secondary compilation; treat them as directional. The gap between *access* (~72%) and *use* (41%) matters: having a tool is not the constraint, so trust and workflow fit are.

**India bottom-up sizing** (users, not revenue; assumptions are labelled)

| Level | Definition | Users | Basis |
| --- | --- | --- | --- |
| TAM (India, education wedge) | All higher-education students | 4.33 crore | [AISHE 2021-22](https://education.gov.in/sites/upload_files/mhrd/files/statistics-new/AISHE%20Book_2021-22_4.pdf) |
| SAM | STEM students (project-heavy courses) | 98.5 lakh | AISHE 2021-22 |
| Reachable SAM | Final-year and PG STEM students running group projects (assumed 25%) | ~25 lakh | Assumption |
| SOM (3 years) | 0.4% of reachable SAM registered; 10% of those paying | ~10,000 registered; ~1,000 paying | Assumption, tested in the pilot |

Small teams, clubs and committees are a second wedge with no reliable public count yet. It will be sized from pilot data.

## 2. Target segments and personas

| Persona | Segment | Context | Top pains | What success looks like |
| --- | --- | --- | --- | --- |
| **Priya**, 21, final-year CSE student | Student project groups (primary) | Leads a 4-person capstone; meets in the lab and on Google Meet free; records on her phone | Nobody takes notes; tasks are forgotten; supervisor asks "what did you decide?" | Notes and task list shared in the group chat within 10 minutes of the meeting |
| **Arjun**, 29, team lead at a 10-person agency | Small teams (secondary) | Weekly sprint and client calls across Zoom and in person | Writing minutes takes 30+ minutes; client decisions get disputed later | Decisions with quoted evidence; tasks with owners and dates; exportable minutes |
| **Meera**, 20, cultural-committee secretary | Clubs and committees (secondary) | Monthly committee meetings, mostly in person | Formal minutes are required; drafting them is a chore | A PDF of minutes in the required format, ready to circulate |
| **Rahul**, 26, researcher | Individuals (later) | Interviews and lectures | Searching long recordings | Searchable transcripts with timestamps |

**Jobs to be done:** "When a meeting ends, help me capture what was decided and who must do what, so nothing falls through the cracks and nobody disputes it later."

## 3. Competitive landscape

Prices per user per month, as checked by an aggregator between 29 Oct and 2 Nov 2026 ([Stork.ai](https://www.stork.ai/blog/otter-ai-alternatives-2026)); Zoom from [Rework](https://resources.rework.com/libraries/ai-terms/what-is-zoom-ai-companion). Verify on vendor pages before quoting externally.

| Product | Free plan | Entry paid plan (annual / monthly billing) | Capture model | Gap MeetWise can exploit |
| --- | --- | --- | --- | --- |
| Otter.ai | 300 min/month; 30 min per conversation | Pro $8.33 / $16.99 | Live assistant, uploads | USD pricing; free cap too small for long meetings |
| Fathom | Unlimited recordings; some AI features limited | Premium $16 / $20 | Bot, or bot-free on Mac (beta) | Centred on video calls; not built for in-person audio |
| Fireflies.ai | 400 storage min per seat; 20 AI credits/month | Pro $10 / $18 | Meeting bot | Bot-centred; credits limit AI use |
| tl;dv | Unlimited meetings and AI notes | Pro EUR 18 / EUR 29 | No bot required | Sales and CRM focus; EUR pricing |
| Read.ai | 5 transcripts/month; 1-hour cap | Pro $15 / $19.75 | Not stated | Tight free cap |
| Granola | Notes kept 30 days | Business $14 | Bot-free, captures device audio | Desktop-first; history limits |
| Zoom AI Companion | Limited on the free Basic plan | Included with paid Zoom Workplace plans | Built into Zoom | Zoom-only; needs a paid plan |
| Microsoft Copilot / Google Gemini in Meet | Bundled with business suites | Suite licences | Built into Teams / Meet | Enterprise-centred; costly for students |

**What incumbents do well:** accuracy, integrations, live capture, compliance certifications. **Where they are weak for our segments:** in-person and phone-recorded meetings, transparency about *why* a task was assigned, INR pricing, and student budgets.

**Positioning statement.** For student project groups and small teams who meet anywhere — in person, on the phone or online — MeetWise is the meeting-notes tool that turns any recording into decisions and tasks you can trust. Unlike bot-based note-takers, it works from any upload. Every task and decision links to the exact words that support it, and plans are priced for Indian budgets.

## 4. Market requirements

| ID | Market requirement | Priority | Persona | PRD epic |
| --- | --- | --- | --- | --- |
| MR-01 | Accept recordings from any source: phone, laptop, in-person, exported call recordings | Must | All | E2 Ingestion |
| MR-02 | Get usable notes within minutes of upload | Must | Priya, Arjun | E3, E4 |
| MR-03 | Never invent owners, dates or decisions; show evidence for each | Must | All | E4 Analysis |
| MR-04 | Let users correct anything before sharing | Must | All | E5 Review |
| MR-05 | Track tasks to completion | Should | Priya, Arjun | E7 Tasks |
| MR-06 | Produce shareable minutes (PDF, Markdown, copy to chat) | Must | Meera, Arjun | E8 Export |
| MR-07 | Find past decisions quickly | Should | Arjun, Rahul | E6, E12 |
| MR-08 | Handle Indian-accented English and code-switched speech reasonably | Must (English); Could (Hinglish) | All | E3 |
| MR-09 | Keep private meetings private; easy deletion; clear consent | Must | All, SH-07 | E9 Privacy |
| MR-10 | Affordable in INR with a useful free tier | Must (startup path) | Priya, Meera | Pricing |
| MR-11 | Show who said what (speaker labels) | Should | Arjun, Meera | E3 |
| MR-12 | Share notes with the group without making everyone sign up | Should (V1) | Priya, Meera | E8, E11 |
| MR-13 | Team space where members see shared meetings and their own tasks | Could (V1) | Arjun | E11 Teams |
| MR-14 | Reminders for due tasks | Could (V1) | Priya, Arjun | E13 |
| MR-15 | Accessible, works on a phone browser | Must | All | NFRs |

## 5. Pricing hypothesis (startup path; tested in the pilot, not charged)

| Plan | Price | Includes | Rationale |
| --- | --- | --- | --- |
| Free | ₹0 | 3 meetings/month, up to 45 min each, 30-day audio retention | Enough for a weekly student group to try it |
| Student | ₹149/month (₹1,199/year) | 10 hours/month, history, exports | About a fifth of Otter Pro's annual-billing price ($8.33 ≈ ₹733) at ~₹88/USD |
| Pro | ₹399/month | 20 hours/month, speaker labels, priority processing | Small-team leads; AI cost stays under the price even at full use (about ₹360); typical use (6 hours) costs about ₹108 |
| Team (V1+) | ₹299/seat/month | Shared workspace, shared tasks | Tested only through survey questions |

Cost per hour is about ₹18 (doc 01). Fair-use caps protect margins from heavy users.

## 6. Go-to-market (after Gate 4, if "go")

1. **Campus-led:** ambassadors in 5 engineering colleges; a capstone-season campaign (Jan–Apr).
2. **Community:** posts in student developer communities, LinkedIn build-in-public updates, a Product Hunt launch.
3. **Product-led:** every exported PDF and share link carries a small "Made with MeetWise" footer (removable on paid plans).
4. **Partnerships:** college incubation cell; faculty who supervise many projects.

## 7. Validation plan

| Hypothesis | Test | Pass signal | When |
| --- | --- | --- | --- |
| H1: Groups struggle to capture decisions and tasks | 8 interviews (questions below) | ≥ 6 of 8 describe a recent dropped task or disputed decision | Sprints 1–2 |
| H2: Upload-first fits their meetings | Interviews plus pilot data on source type | ≥ 50% of pilot meetings are not from Zoom, Meet or Teams | Pilot |
| H3: Evidence links raise trust | A/B in usability sessions (evidence shown vs hidden) | Trust score higher with evidence for ≥ 70% of testers | Sprint 6 |
| H4: Users will pay ₹149+ | Pilot exit survey plus pre-order link | ≥ 10 users commit, or ≥ 5 pre-orders | Mar 2027 |

**Interview questions:** 1. Tell me about your last group meeting. 2. How were notes taken? By whom? 3. What happened to the tasks agreed? 4. Have you ever disagreed about what was decided? 5. Where do your meetings happen? 6. What tools have you tried, and why did you stop? 7. What would you pay to never write minutes again?
