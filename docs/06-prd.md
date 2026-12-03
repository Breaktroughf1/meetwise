# 06 · Product Requirements Document (PRD)

> Planning pack baseline (10 Nov 2026); extended post-M8 with offline air-gapped local AI, video uploads, interactive media playback, task exports, follow-up drafter, and meeting domain templates (see `docs/08-technical-design.md` and `docs/decisions.md`).

The PRD defines 13 epics and 73 functional requirements (plus 12 non-functional), each with an ID, acceptance criteria, a MoSCoW priority and a target release. R0 (MVP, 13 Dec 2026) needs every *Must* tagged R0. The IDs here are used by the FSD, the technical design, the tests and the Claude Code backlog.

## 1. Releases

| Release | Date | Exit condition |
| --- | --- | --- |
| Demo build | 14 Nov 2026 | Demo plan section 4 checklist (CR-001) |
| R0 MVP | 13 Dec 2026 | All R0 *Must* requirements pass; release criteria in section 5 met |
| R1 Academic | 10 Jan 2027 | All R1 requirements pass; evaluation targets O-2 to O-4 met |
| R2 V1 Beta | 21 Feb 2027 | All R2 *Must* and *Should* pass; pilot onboarding ready |
| R3 Pilot | 14 Mar 2027 | R3 items done; pilot metrics collected |

## 2. Users and roles

- **Owner (R0):** a signed-in user who owns personal meetings.
- **Workspace member (R2):** can view the workspace's meetings and edit tasks assigned to them.
- **Workspace admin (R2):** invites and removes members; deletes workspace meetings.
- **Share-link viewer (R2):** anyone with an unexpired link; read-only; sees no audio.

## 3. Functional requirements

Format: *As a user, I want…* is implied for every row. Priority: M = Must, S = Should, C = Could.

### E1 — Account and access (AUTH)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| AUTH-01 | Register with email and password | Valid email; password ≥ 10 characters; must tick "I am 18 or older" and accept the privacy notice; email verification sent | M | R0 |
| AUTH-02 | Sign in and sign out | Session persists across reloads; sign-out clears tokens; 5 failed attempts trigger a cooldown (Supabase rate limit) | M | R0 |
| AUTH-03 | Reset a forgotten password | Reset email link valid for ≤ 1 hour; generic message whether or not the email exists | M | R0 |
| AUTH-04 | See only my own data | Every API call and database row is scoped to the user (RLS); cross-user tests return 404/403 | M | R0 |
| AUTH-05 | Delete my account | Deletes profile, meetings, transcripts, analyses, tasks and stored files within 24 hours; confirmation required | M | R1 |
| AUTH-06 | Sign in with Google | OAuth via Supabase; same 18+ and notice step on first sign-in | C | R2 |

### E2 — Meeting ingestion (ING)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| ING-01 | Create a meeting with title, date and optional participant names | Title 1–120 characters; date defaults to today; up to 20 participant names (used as name hints) | M | R0 |
| ING-02 | Upload audio | MP3, WAV, M4A accepted (WEBM, OGG: S); ≤ 50 MB; ≤ 60 min; others rejected with a clear message (demo: ≤ 25 MB, ≤ 30 min) | M | R0 |
| ING-03 | Upload a transcript file | TXT, DOCX, VTT, SRT; ≤ 2 MB; ≤ 120,000 characters; text extracted; timestamps kept for VTT/SRT (demo plan: TXT only; MVP: all four formats) | M | R0 |
| ING-04 | Paste transcript text | Text box; same limits as ING-03 | S | R0 |
| ING-05 | Uploads are checked for safety | Server checks extension, MIME type *and* file signature (magic bytes); duration read from the file headers at upload (MVP: tinytag, no subprocess); random storage name; private bucket | M | R0 |
| ING-06 | Confirm consent before upload | Required checkbox: "Everyone in this recording knows it is being processed by MeetWise and its AI providers"; timestamp stored with the meeting | M | R0 |
| ING-07 | See upload progress | Progress bar with percentage; cancel button | M | R0 |
| ING-08 | Record audio in the browser | MediaRecorder up to 60 min, then uploads like ING-02 | C | R2 |

### E3 — Transcription (STT)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| STT-01 | Audio is transcribed automatically | Job starts after upload; transcript saved as segments; failures leave status *failed* with a retry option | M | R0 |
| STT-02 | Transcript has timestamps | Each segment has start and end times (ms); shown as mm:ss | M | R0 |
| STT-03 | Speaker labels | Diarization shown as speaker labels when available: Speaker 1, 2… from local speaker detection (pyannote, opt-in) or Speaker A, B… from AssemblyAI; never claimed if unavailable (local transcripts without speaker detection show a single Speaker 1) | S | R1 |
| STT-04 | Rename speakers | Map a speaker label (e.g. Speaker 1 or Speaker A) to a name; applies to transcript and is passed to the LLM on re-analysis | S | R1 |
| STT-05 | Name and term hints | Participant names and up to 50 custom terms sent as vocabulary hints where the provider supports it | C | R1 |
| STT-06 | English supported, with Indian accents | Language fixed to English in R0–R2; WER targets in tab 14 | M | R0 |

### E4 — AI analysis (AI)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| AI-01 | Overview | 40–120 words; neutral; states purpose and outcome | M | R0 |
| AI-02 | Key points by topic | 3–10 topics, each with 1–5 bullets | M | R0 |
| AI-03 | Decisions with evidence | Each decision has text plus an evidence quote (≤ 300 characters) and segment reference; suggestions never labelled as decisions | M | R0 |
| AI-04 | Action items | Fields: task, owner (string or null), due_date (ISO date or null), due_date_text (original words), status=pending, evidence, segment ref, needs_review, confidence (high/medium/low) | M | R0 |
| AI-05 | Open questions | Unresolved questions listed; may be empty | M | R0 |
| AI-06 | Never invent | Owner or date not clearly stated → null plus needs_review=true; checked by the faithfulness tests in tab 14 | M | R0 |
| AI-07 | Relative dates resolved safely | "by Friday" becomes an ISO date only when the meeting date makes it unambiguous; otherwise keep the text and flag it | M | R0 |
| AI-08 | Long meetings handled | Transcripts over the chunk threshold (default 25,000 tokens) are chunked with overlap; nothing truncated; tasks keep their segment refs | M | R0 |
| AI-09 | Output always valid | JSON validated against the Pydantic schema; up to 2 repair retries; then *failed* with a readable error | M | R0 |
| AI-10 | Transcript cannot hijack the AI | Transcript passed as delimited data; injection test set passes (tab 15) | M | R0 |
| AI-11 | Regenerate analysis | Re-runs AI; warns that unconfirmed AI items will be replaced; confirmed or user-edited items are kept | S | R0 |
| AI-12 | Evidence is checked in code | Each evidence quote must fuzzy-match the transcript (similarity ≥ 0.85); otherwise needs_review=true | M | R0 |
| AI-13 | Model and prompt version recorded | Each analysis stores provider, model, prompt version, token counts and cost estimate | M | R0 |

### E5 — Review and edit (REV)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| REV-01 | Meeting detail page | Header, Summary, Decisions, Action items, Open questions, Transcript (FSD S-05) | M | R0 |
| REV-02 | Edit summary, key points, decisions, open questions | Inline editing; autosave within 2 s; edited items marked "Edited" | M | R0 |
| REV-03 | Add, edit, delete action items | All fields editable; date picker; deletion undoable for 10 s | M | R0 |
| REV-04 | Confirm AI items | "Confirm" clears needs_review; "Confirm all" with a count prompt | M | R0 |
| REV-05 | Edit the transcript, keep the original | Edits saved as a new version; "View original" toggle | S | R0 |
| REV-06 | Jump from evidence to source | Clicking evidence scrolls to and highlights the segment; plays audio from its start time | S | R1 |
| REV-07 | AI disclaimer | Persistent banner on unconfirmed notes, wording from tab 15 | M | R0 |

### E6 — History and dashboard (HIS)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| HIS-01 | Meeting list | Newest first; title, date, duration, status badge, open-task count; 20 per page | M | R0 |
| HIS-02 | Filter by title and date | Search box (title contains) plus a date-range filter | M | R0 |
| HIS-03 | Full-text search | Searches transcripts and notes (Postgres FTS); results show a snippet | S | R1 |
| HIS-04 | Delete a meeting | Confirmation; deletes rows and stored files; gone from lists immediately | M | R0 |
| HIS-05 | Dashboard | Cards: total meetings, open tasks, overdue tasks; 5 most recent meetings | M | R0 |

### E7 — Tasks (TSK)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| TSK-01 | Task status | pending, in_progress, completed; shown with icon + text, not colour alone | M | R0 |
| TSK-02 | My Tasks page | All tasks across meetings; filter by status, owner, due; sort by due date | S | R0 |
| TSK-03 | Overdue highlight | Past due and not completed → "Overdue" badge | S | R0 |

### E8 — Export and share (EXP)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| EXP-01 | PDF export | Title, date, participants, overview, key points, decisions, tasks table, open questions, AI disclaimer; long tables flow across pages; file `meeting-notes-YYYY-MM-DD-<slug>.pdf` | M | R0 |
| EXP-02 | Markdown export | Download `.md` and copy to clipboard | M | R0 |
| EXP-03 | Copy as chat text | Plain text formatted for WhatsApp or Slack (bold via *asterisks*) | S | R0 |
| EXP-04 | Read-only share link | Expiry 1, 7 or 30 days; revocable; no audio; viewers see the disclaimer | S | R2 |

### E9 — Privacy and data control (PRV)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| PRV-01 | Audio retention setting | Default: delete audio 30 days after processing; options 7 days, 30 days, keep; a daily job enforces it | M | R1 |
| PRV-02 | Provider disclosure | Upload page and privacy notice name the speech-to-text and LLM providers and their data use | M | R0 |
| PRV-03 | Download my data | JSON export of all my meetings and tasks | S | R3 |
| PRV-04 | Grievance contact | Contact form and email in the app; responses within 90 days (tab 15) | M | R3 |
| PRV-05 | No AI provider training | Only paid or no-training API tiers used for real user data; enforced by config check at startup | M | R0 |

### E10 — Operations (OPS)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| OPS-01 | Processing status | States: uploaded → transcribing → analyzing → completed / failed (FSD section 3); polled every 3 s; retry on failed | M | R0 |
| OPS-02 | Usage caps | Per-user monthly audio-minute cap (default 300 in the pilot); clear message when reached | M | R2 |
| OPS-03 | Error tracking | Sentry on frontend and backend, with PII scrubbing | S | R1 |
| OPS-04 | Health check | `GET /api/health` (public), returning version and dependency status | M | R0 |
| OPS-05 | Cost logging | Minutes and tokens per job; admin script sums monthly cost | M | R0 |

### E11 — Team workspaces (TEAM, V1)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| TEAM-01 | Create a workspace and invite by email | Invite link expires in 7 days; up to 20 members | M | R2 |
| TEAM-02 | Roles | Admin and member; RLS enforces workspace membership | M | R2 |
| TEAM-03 | Choose personal or workspace space at upload | Can move a meeting from personal to a workspace (not back) | M | R2 |
| TEAM-04 | Link a task owner to a member | Owner text can be linked to a member; that member sees it in My Tasks | S | R2 |

### E12 — Search across meetings (SRCH, V1)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| SRCH-01 | Semantic search | pgvector embeddings of segments and notes; results link to the meeting and timestamp | S | R2 |
| SRCH-02 | Ask questions across meetings | Answers cite meetings and segments; says "not found" when unsupported | C | R2 |

### E13 — Engagement (ENG, V1)

| ID | Requirement | Acceptance criteria | Pri | Rel |
| --- | --- | --- | --- | --- |
| ENG-01 | Due-task email reminders | Daily digest at 08:00 IST for tasks due today or overdue; opt-out link | S | R2 |
| ENG-02 | In-app feedback | Thumbs up/down on notes plus a free-text box; stored with the meeting ID | M | R2 |
| ENG-03 | Product analytics | Privacy-friendly events (section 6); no transcript content in events | M | R2 |
| ENG-04 | Onboarding | First-run guide plus a sample meeting to explore | S | R3 |
| ENG-05 | ~~Pricing page~~ **Removed** (v1.4.3, 2026-12-03) | MeetWise offers no paid plans; the pricing page and waitlist built in M8 were removed | – | – |

## 4. Non-functional requirements

| ID | Category | Requirement |
| --- | --- | --- |
| NFR-01 | Performance | p95 upload-to-completed ≤ 5 min for 30-minute audio; API p95 ≤ 500 ms for non-processing endpoints; first page load ≤ 3 s on a 4G connection |
| NFR-02 | Capacity | 20 concurrent processing jobs in R2; 500 registered users without redesign |
| NFR-03 | Availability | Best effort in R0–R1; 99% monthly during the pilot (excluding provider outages) |
| NFR-04 | Security | OWASP ASVS Level 1 controls; HTTPS only; secrets only on the server; RLS on every table; dependency scanning in CI (tab 15) |
| NFR-05 | Privacy | DPDP-aligned notice, consent and deletion; data minimisation; PII-free logs |
| NFR-06 | Accessibility | WCAG 2.2 AA: keyboard navigation, visible focus, contrast ≥ 4.5:1, labelled controls, status never shown by colour alone |
| NFR-07 | Compatibility | Latest 2 versions of Chrome, Edge, Firefox, Safari; Android Chrome; layouts from 360 px wide |
| NFR-08 | Maintainability | Backend line coverage ≥ 70% and frontend ≥ 50% by R1; lint and type checks pass; ADRs for major decisions |
| NFR-09 | Observability | Structured JSON logs with request and job IDs; Sentry; job durations recorded |
| NFR-10 | Cost | AI cost ≤ USD 0.30 per audio hour; alerts at 80% of the monthly budget |
| NFR-11 | AI quality | Action-item F1 ≥ 0.80, unsupported items ≤ 5%, WER ≤ 15% on clean audio (tab 14) |
| NFR-12 | Portability | Providers swappable through config; no provider SDK calls outside `services/providers/` |

## 5. R0 release criteria (MVP acceptance checklist)

- [ ] A new user can register, verify email, sign in and reach the dashboard.
- [ ] Uploading a supported audio file shows progress, then status changes, then completed notes.
- [ ] At least three end-to-end audio-to-notes runs pass on recordings of 5, 20 and 45 minutes.
- [ ] A transcript upload (TXT and DOCX) produces notes without transcription.
- [ ] Transcript and all notes can be viewed and edited; edits persist after reload.
- [ ] Action items have editable owner, due date and status; unknown values show *Not specified* plus *Needs review*.
- [ ] Every decision and action item shows evidence; a fabricated evidence quote is flagged (AI-12 test).
- [ ] PDF and Markdown exports are readable and include the disclaimer.
- [ ] Cross-user access tests pass at the API and database level.
- [ ] Unsupported, empty, oversized and corrupted files are rejected with clear messages.
- [ ] Deleting a meeting removes its files and rows.
- [ ] The app is deployed at a public HTTPS URL; CI is green on `main`.

## 6. Analytics events (R2+, no content)

`signed_up`, `meeting_created {source_type, duration_bucket}`, `processing_completed {duration_s, model}`, `processing_failed {stage, error_code}`, `notes_viewed`, `item_confirmed`, `item_edited {field}`, `item_deleted`, `export {format}`, `share_link_created`, `feedback {rating}`.

## 7. Open questions

- Q-01: Does the institution need a specific report template or demo format? (owner: you; by 22 Nov 2026)
- Q-02: Is a 60-minute cap enough for target meetings? Check in interviews; raise to 90 minutes in R2 if needed.
- Q-03: Should task owners be free text only, or matched to participant names? R0: free text plus a suggestion list from participants.
