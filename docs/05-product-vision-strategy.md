# 05 · Product Vision Board & Product Strategy

> Planning baseline (10 Nov 2026), updated 22 Nov 2026 with the 100% offline air-gapped local AI pillar and post-M8 capabilities implemented on `develop`.

MeetWise's strategy: win trust first, then win the team. Phase one makes a single user's notes demonstrably accurate, with evidence for every item. Phase two turns those trusted notes into a shared team record. Live capture and integrations come only after both work.

## 1. Product vision board

| Vision | Target group | Needs | Product | Business goals |
| --- | --- | --- | --- | --- |
| **No decision or task is ever lost after a meeting.** | **Primary:** student project groups in India (final-year and PG). **Secondary:** small teams (5–20 people), clubs and committees. **Later:** individuals with interviews or lectures. | Capture decisions and tasks without a note-taker. Trust the notes enough to share them. Follow tasks to completion. Work with any recording, anywhere. Fit a student budget. | Web app: upload a recording or transcript; get an overview, decisions, tasks and open questions, each with evidence; review, edit, track, export and share. Works in a phone browser. | **Academic:** distinction-grade project by 10 Jan 2027. **Validation:** 30+ pilot users, 25%+ week-4 retention, 10+ committed payers by 14 Mar 2027. **Later:** break even at about 37 paying users. |

## 2. Strategic pillars

1. **Faithful by construction.** Evidence is required for every decision and task. Unknown stays unknown (`null` plus a *Needs review* flag). Users review before anything is "confirmed". This is the main differentiator, so it is enforced in code and measured in every release.
2. **Any meeting, anywhere.** Upload-first works with in-person meetings, phone recordings and every call platform, with no bot to admit and no host permission needed.
3. **Built for Indian teams.** Tuned and tested on Indian-accented English; INR pricing; DPDP-ready privacy; works on low-end phones and slow connections.
4. **From notes to follow-through.** Tasks have owners, dates and status, plus one-click GitHub/Linear/Jira exports, personalized follow-up email drafting, team workspaces, share links and daily email reminders.
5. **100% offline & air-gapped option (added 22 Nov 2026).** Regulated teams and privacy-conscious users can run transcription (`Faster-Whisper large-v3-turbo`), structured notes (`Ollama Qwen 2.5 7B Instruct`), and semantic search (`nomic-embed-text`) entirely on a local consumer GPU (8 GB VRAM) with zero outbound data egress.

## 3. Product principles (use these to settle design debates)

- **Evidence over eloquence.** A plain, verified item beats a polished but unsupported one.
- **The user is the editor.** AI drafts; humans confirm. Every AI field is editable, and the original transcript is always kept.
- **Fewer, finished features.** Each release ships a complete workflow, not half of several.
- **Private by default.** Nothing is shared or kept longer than the user chooses.
- **Honest about limits.** Show confidence flags, processing errors and AI disclaimers in plain language.

## 4. North-star metric and inputs

**North star: Reviewed Meetings per Week (RMW).** A meeting counts once its user has opened the notes and confirmed or edited at least one action item. RMW captures value delivered (notes were used) and trust (the user engaged with the output).

| Input metric | Definition | MVP target (academic test) | Pilot target |
| --- | --- | --- | --- |
| Activation | New user processes a first meeting within 24 hours of signup | n/a | ≥ 60% |
| Processing success rate | Uploads reaching *completed* without manual retry | ≥ 95% | ≥ 97% |
| Time to notes | Upload to completed, 30-minute recording, p95 | ≤ 5 min | ≤ 5 min |
| Extraction quality | Action-item F1 on the gold set | ≥ 0.80 | ≥ 0.85 |
| Edit rate | Share of AI action items the user edits or deletes | Track only | ≤ 25% |
| Repeat use | Users who process a 2nd meeting within 14 days | n/a | ≥ 40% |
| Retention | Users active in week 4 | n/a | ≥ 25% |

## 5. Competitive strategy

We will not out-feature Otter, Fireflies or Fathom on integrations or live capture. Instead we will:

- **Own a wedge** (student groups and small Indian teams) where incumbents are poorly priced and bot-based capture doesn't fit.
- **Make trust visible:** evidence quotes, review flags and a published evaluation of our own accuracy.
- **Move fast on feedback:** a solo builder with Claude Code can ship weekly; pilot feedback goes into the next sprint.

## 6. Roadmap

| Release | Date | Theme | Key capabilities |
| --- | --- | --- | --- |
| Demo build | 14 Nov 2026 | Show the core promise | Auth; audio or transcript upload; transcription; notes with evidence and review flags; edit and confirm tasks; Markdown and print-PDF export |
| R0 MVP | 13 Dec 2026 | One user, one meeting, trusted notes | Auth; upload audio or transcript; transcription with timestamps; summary, decisions, tasks and open questions with evidence; review and edit; task status; history and search by title; PDF and Markdown export; delete |
| R1 Academic | 10 Jan 2027 | Quality and proof | Evaluation harness and report; speaker labels shown; long-meeting chunking hardened; accessibility pass; retention settings; demo script |
| R2 V1 Beta | 21 Feb 2027 | From notes to team record | Team workspaces with invites; read-only share links; cross-meeting search (keyword plus semantic); "My tasks" across meetings; email reminders for due tasks; feedback widget; usage caps |
| R3 Pilot / launch candidate | 14 Mar 2027 | Prove demand | Pilot with 30+ users; onboarding; analytics dashboard; pricing page (no checkout); DPDP notice and grievance contact; go/no-go |
| Later (only if "go") | Q2 2027 onward | Grow | Payments (Razorpay); Hinglish and Hindi transcription; calendar import; Notion and Trello export; meeting-bot capture; mobile recording PWA |

## 7. Explicit non-goals (until after Gate 4)

Real-time transcription or live meeting bots; enterprise SSO and admin consoles; HIPAA or SOC 2 certification; native mobile apps; multiple LLM providers live at once (one active provider, one configured fallback); automatically sending tasks to other people without user review.
