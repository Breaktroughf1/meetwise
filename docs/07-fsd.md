# 07 · Functional Specification Document (FSD)

> Updated 22 Nov 2026 to include video uploads (MP4/WebM/MOV/MKV), interactive click-to-seek media playback with karaoke transcript sync, GitHub/Linear/Jira task exports, personalized follow-up email drafts, and meeting domain templates.

The FSD specifies how each of MeetWise's 10 screens, the processing state machine, 20 business rules and the error catalogue behave. Build and test against this document. Requirement IDs refer to the PRD (`docs/06-prd.md`).

## 1. Screen inventory and navigation

Layout: a left sidebar (Dashboard, Meetings, Tasks, Settings) that collapses to a bottom bar under 768 px wide. The top bar holds the page title, a **New meeting** button and the profile menu.

| ID | Screen | Route | Purpose | PRD refs | Rel |
| --- | --- | --- | --- | --- | --- |
| S-01 | Sign in / Register / Reset | `/login`, `/register`, `/reset` | Access | AUTH-01..03 | R0 |
| S-02 | Verify email / onboarding | `/welcome` | 18+ and notice confirmation; first-run tips | AUTH-01, ENG-04 | R0 |
| S-03 | Dashboard | `/` | Overview and recent meetings | HIS-05 | R0 |
| S-04 | New meeting | `/meetings/new` | Upload or paste, plus consent | ING-01..07, PRV-02 | R0 |
| S-05 | Meeting detail | `/meetings/:id` | Review notes and transcript | REV-*, AI-*, STT-* | R0 |
| S-06 | Action-item editor | Drawer on S-05 and S-08 | Edit one task | REV-03, TSK-01 | R0 |
| S-07 | Meetings (history) | `/meetings` | List, search, delete | HIS-01..04 | R0 |
| S-08 | Tasks | `/tasks` | Tasks across meetings | TSK-02, TSK-03 | R0 |
| S-09 | Export preview | Modal on S-05 | PDF, Markdown, chat text | EXP-01..03 | R0 |
| S-10 | Settings | `/settings` | Profile, retention, data, delete account | AUTH-05, PRV-01, PRV-03 | R0/R1 |
| S-11 | Workspace and members | `/workspaces/:id` | Team management | TEAM-* | R2 |
| S-12 | Shared notes (public) | `/s/:token` | Read-only notes | EXP-04 | R2 |
| S-13 | Ask | `/ask` | Questions across meetings | SRCH-01, SRCH-02 | R2 |
| S-14 | Meeting templates | `/templates` | Custom AI extraction templates | — (post-M8) | R2 |

## 2. Screen specifications

### S-01 Sign in / Register

- **Register fields:** your name ("Your name", required, 1–80 characters, spaces collapsed; hint "The name people use for you in meetings. Tasks given to that name show under Tasks › Assigned to me."; sent as `display_name` in sign-up metadata and stored on the profile, editable in S-10); email; password (≥ 10 characters, with a show/hide toggle); confirm password; checkbox "I am 18 or older" (required); checkbox "I have read the Privacy Notice" (required, linked). Pass `adult_confirmed: true` and `privacy_notice_version` in Supabase sign-up metadata (the DB trigger requires it). Passwords found in known data breaches are refused (E-AUTH-06).
- **Behaviour:** submit stays disabled until valid. On success: "Check your inbox to verify your email." Email confirmation is on (DD-06 paid); the confirmation link signs the user in and opens the dashboard. Local development can switch it off with `MAILER_AUTOCONFIRM=true`. A duplicate email shows the same neutral message (no account enumeration).
- **Sign in:** email and password; "Keep me signed in on this device" checkbox (off by default: the session ends when the tab closes or after 30 minutes without activity, E-AUTH-07; on: kept on this device, ended by the server after 7 days unused or 30 days); "Forgot password?" link. Errors: E-AUTH-01 (invalid credentials), E-AUTH-02 (unverified), E-AUTH-03 (too many attempts).

### S-03 Dashboard

- Three stat cards: **Meetings** (total), **Open tasks** (pending + in_progress), **Overdue** (due < today and not completed). Each card links to a filtered list.
- "Recent meetings": the last 5 by meeting date, with title, date, status badge and open-task count.
- Empty state: illustration, "Upload your first meeting" button, and a "Try a sample meeting" link (R3).
- In-progress meetings show a live status chip that refreshes every 3 s.

### S-04 New meeting

| Element | Spec |
| --- | --- |
| Title | Required, 1–120 characters; placeholder "Sprint planning – week 3" |
| Meeting date | Date picker; default today; cannot be more than 1 day in the future (BR-07) |
| Participants | Optional tag input, up to 20 names (each ≤ 60 characters) |
| Names and terms | Audio only, optional (STT-05). Text box labelled "Names and terms (optional)", one entry per line or separated by commas: product names, acronyms, unusual names. Up to 50 entries, each ≤ 50 characters and ≤ 6 words. Helper text: "Helps the transcript spell names and jargon correctly." Sent with the participant names to the transcription provider as vocabulary hints; not used for the notes. Invalid input: "Use up to 50 names or terms, each up to 50 characters and 6 words." (server: E-GEN-03 with field `terms`) |
| Input type | Segmented control: **Audio file** · **Video file** · **Transcript file** · **Paste text** · **Record audio** |
| Meeting template | Built-in: **General meeting** (default; "Summary, decisions and action items."), **Sprint planning or review**, **Sales discovery or demo**, **One-to-one**, **Executive or board briefing**, plus the user's own templates (S-14), shown as "{name} (Custom)" (`template_type`). |
| File drop zone | Drag-and-drop or browse. Shows accepted formats and limits: "MP3, WAV, M4A up to 50 MB and 60 minutes", "MP4, WebM, MOV, MKV up to 50 MB and 60 minutes", or "TXT, DOCX, VTT, SRT up to 2 MB". |
| Provider notice | "Meetings are transcribed and analysed locally on-device (100% offline via Faster-Whisper and Ollama) or by the configured AI provider; your content is never used for model training." Links to the privacy notice. With `GEMINI_TIER=free` (AI-03): displays the explicit free-tier notice. |
| Consent checkbox | Required (ING-06) |
| Submit | "Upload and process"; disabled until valid; shows upload progress with Cancel |

Client checks run first: extension, size and (audio) duration via the browser's audio metadata. The server repeats every check (BR-01 to BR-04). On success the user is taken to S-05 for the new meeting, in processing state.

### S-05 Meeting detail

- **Header:** title (editable inline), meeting date, duration, source file name, template badge (when non-general), status badge, and actions: *Share*, *Export* and a **More actions** menu with *Draft follow-up email*, *Regenerate analysis*, *Move to workspace* and *Delete meeting*.
- **Sticky Media Player (`MediaPlayer.tsx`):** shown on completed audio/video meetings; streams via `GET /api/meetings/{id}/media` (HTTP 206 Partial Content byte-range seeking) with play/pause, timeline scrubber, volume control, ±10s skip buttons, and playback speed selector (`0.75x`, `1x`, `1.25x`, `1.5x`, `2x`). Clicking any timestamp chip on decisions, action items, evidence quotes, or transcript rows seeks playback immediately and highlights the active spoken segment in real time (**karaoke sync**).
- **Follow-Up Email Drafter (`FollowUpDialog.tsx`):** opened via *More actions → Draft follow-up email* (`POST /api/meetings/{id}/follow-up`); displays a tailored email subject, summary overview, decisions, and per-owner action items with **Copy Email** and **Open in Email Client (`mailto:`)** actions.
- **Regenerate analysis (AI-11):** confirmation dialog "Regenerate the notes?" — "MeetWise will analyse the transcript again. AI items you have not confirmed or edited will be replaced; items you confirmed or edited are kept." Buttons *Cancel* and *Regenerate*. Only for a completed meeting; the page then shows the processing view until the new notes are ready.
- **Processing view:** while status ≠ completed, a stepper (Uploaded → Transcribing → Analysing → Done) with elapsed time. On *failed*: error message (catalogue section 5) plus **Retry**.
- **AI banner (REV-07):** shown while any item has needs_review=true or is unconfirmed: "AI-generated notes may contain errors. Review owners, dates and decisions before sharing."
- **Tabs:** *Notes* (default) and *Transcript*.
- **Notes tab, in order:**
    1. Overview (editable paragraph).
    2. Key points (topics with bullets; add, edit, delete).
    3. Decisions: each shows decision text, an evidence quote in muted italics with a timestamp link, and a Confirm button. A *Needs review* chip appears where flagged.
    4. Action items table: Task · Owner · Due · Status · Review. Unknown owner or date shows "Not specified" in muted text plus a *Needs review* chip. Row click opens S-06. Bulk "Confirm all (n)".
    5. Open questions list.
- **Editing notes (REV-02):** Overview, Key points and Open questions each have an *Edit* button (accessible name "Edit overview", "Edit key points", "Edit open questions") that opens an editor and a *Done* button that closes it. Changes save automatically 1 s after typing stops; a status line reads "Saving…" then "All changes saved". Key points are edited as topic + "Points (one per line, up to 5)" with *Add topic* / *Remove topic*; a topic without a name or points is not saved. Open questions: "Open questions (one per line)". Each decision has *Edit* (field "Decision", Save / Cancel) and *Delete* (dialog "Delete this decision?" — "The decision is removed from these notes. This can't be undone." — *Delete decision*); "Add a decision" adds a user decision (counts as reviewed, no evidence). Edited sections and decisions show an "Edited" chip (icon + text). Edited sections are kept when the notes are regenerated.
- **Transcript tab:** segments with timestamp, speaker label and text; a search box highlights matches; an *Edit transcript* mode; a *View original* toggle once edited; an audio player (if audio was kept) that seeks when a timestamp is clicked.
- **Rename speakers (STT-04):** *Rename speakers* (shown when the transcript has speaker labels) opens a form "Rename speakers" with a field "Name for {label}" per speaker (up to 60 characters) and the note "Names are shown in the transcript and used the next time the notes are regenerated." Buttons *Save names* and *Cancel*. An empty field keeps the original label. Stored segments keep their labels; the mapping is applied when the transcript is shown and when the notes are (re)generated.
- **Editing the transcript (REV-05):** *Edit transcript* turns each segment into a text box labelled "{speaker} at {mm:ss}" with the note "The original transcript is kept. Notes whose quotes no longer match are marked Needs review." Buttons *Save changes* (disabled while a segment is empty; message "A segment can't be empty.") and *Cancel*. Only changed segments are saved; edited segments show an "Edited" chip. Once anything is edited, a *View original* checkbox shows the text as transcribed. Saving re-checks the evidence of unconfirmed, unedited AI items (BR-11) and flags those that no longer match. Not available while the meeting is processing (E-GEN-04).
- **Evidence link (REV-06):** switches to the Transcript tab, scrolls to the segment, highlights it for 3 s and seeks the audio.

### S-06 Action-item editor (drawer)

Fields: Task (required, ≤ 300 characters), Owner (free text with suggestions from participants and speakers), Due date (date picker plus "Clear"), Original wording (read-only `due_date_text`), Status (radio: Pending / In progress / Completed), Evidence (read-only quote with *Go to transcript*). Buttons: Save, Cancel, Delete. Saving any field sets `edited_by_user=true` and `needs_review=false`.

### S-07 Meetings

Table with Title · Date · Duration · Status · Open tasks · actions (Open, Delete). Search box (title, debounced 300 ms), date-range filter, pagination of 20. R1 adds a *Search inside meetings* toggle for full-text search with snippets. *(Built in M3, HIS-03: checkbox "Search inside meetings (transcripts and notes)"; the search label then reads "Search inside meetings"; results are ordered by relevance and show a snippet under the title with the matching words highlighted (icon-free `mark`, plain text, screen-reader prefix "Match:"). Searches transcripts (current, edited text), the current notes, decisions, tasks and titles; date filters still apply.)*

### S-08 Tasks

Table with Task · Meeting (link) · Owner · Due · Status. Filters: status (default: not completed), owner text, due (Overdue / This week / No date). Sort by due ascending with no-date last. Inline status change.

*Renamed from "My Tasks" (owner decision, 2026-11-23): the page lists every task of the user's meetings, not only the user's own.*
- **Show:** segmented control "All tasks" (default) / "Assigned to me" (URL `?show=mine`, API `assigned=true`).
- **Assigned to me:** a task linked to the user's account (TEAM-04); or, when linked to nobody, a task whose owner text matches the user's display name (case- and space-insensitive; the full name or its first word, so "Ravi" matches "Ravi Kumar" and "Ravindra" does not). A first-name-only match does not count when another participant of that meeting has the same first name (for "Sarah Chen", owner "Sarah" in a meeting with "Sarah Lee" is not hers). Matching only filters the list; it never writes an owner (AI faithfulness).
- **Chips:** such tasks show "Linked to you" or "Matches your name" in both views.
- **No display name:** quiet notice "Only tasks linked to you are shown. Add your name in Settings to also see tasks whose owner is you by name."
- **Empty (Assigned to me):** "No tasks are assigned to you." / "Tasks linked to you, or whose owner matches your name, appear here."

### S-09 Export preview

Dialog "Export notes", opened from the *Export* button in the S-05 header. Shows the rendered notes (region "Export preview"). Buttons: **Download PDF**, **Download Markdown**, **Copy Markdown**, **Copy for chat**, plus issue-tracker exports (**Copy GitHub Issues**, **Copy Linear Tasks** via `POST /api/meetings/{id}/export-tasks`, formatting each task with owner, due date, labels, and verbatim transcript quote blockquote). Option: "Include unconfirmed items (marked “(unconfirmed)”)" (default on; unticked, the preview and every export leave out unconfirmed decisions and tasks). After copying, a status line confirms clipboard copy. Escape or *Close export* closes it. Built in M2: the PDF is generated on the server (EXP-01, file `meeting-notes-YYYY-MM-DD-<slug>.pdf`); chat text uses *asterisks* for headings and neutralises formatting characters inside the content (EXP-03). Browser print of the page still works.

### S-10 Settings

Profile (display name); **Two-step verification** (RR-5: set up with an authenticator app via QR code or key plus a 6-digit code; turn off; once on, sign-in asks for a code on `/mfa` and the API refuses password-only sessions with E-AUTH-05); Audio retention (7 days / 30 days default / keep; built in M3, PRV-01: section "Audio retention", radio options "7 days", "30 days (default)", "Keep until I delete the meeting" under the legend "Delete recordings this long after they are processed. Transcripts and notes are kept."; saves on change and shows "Saved"); **Download my data** (PRV-03, built in M8: section "Download my data" with "A JSON file with your profile and every meeting you created: transcripts, notes, decisions, action items and feedback. Audio recordings are not included." and *Download my data* ("Preparing…", then "Downloaded"); the file `meetwise-data-{yyyy-mm-dd}.json`, format `meetwise-export/1`, holds only meetings the user owns, never other members' workspace meetings; 10 downloads per hour, E-GEN-05); **Delete account** (type DELETE to confirm; signs out); links to the privacy notice and grievance contact.

### Getting started and the sample meeting (ENG-04, built in M8)

- **Dashboard (S-03):** while the user has no meetings other than the sample, a card **Get started with MeetWise** with *Hide this guide* (remembered in this browser) and three steps: "1. Explore a sample meeting" — "See notes, decisions and action items, each with the line it came from." *Open the sample meeting* ("Opening…"); "2. Add your own meeting" — "Upload a recording or transcript, paste text, or record in the browser." link *New meeting*; "3. Check and confirm" — "AI can be wrong: confirm each action item, owner and due date, or fix it. Items marked Needs review had no clear evidence."
- **Sample meeting:** "Sample: Capstone sprint planning" (10 Nov 2026; Priya, Ravi, Anita), built from a made-up script with the canned demo notes and the usual checks (evidence, owners, dates); no AI provider is called. One per user (asking again opens it); an ordinary meeting the user owns (edit, export, delete, then create it again). S-05 shows the note "This is a sample meeting from a made-up script. Explore it, edit it or delete it whenever you like." Its tasks never trigger email reminders (ENG-01). Limit 10 per hour (E-GEN-05).

### Plans and pricing (ENG-05, built in M8)

- **Pricing** (`/pricing`, public; linked from Sign in and Settings): "Plans and pricing" — "MeetWise is free during the pilot. These are the plans we plan to offer: join the waitlist for the one you would buy. Nothing is charged and no payment details are asked for." Four cards from MRD §5: Free (₹0; "No waitlist needed."), Student (₹149/month or ₹1,199/year), Pro (₹399/month), Team (₹299/seat/month; "Later; tell us if your team wants it."). Signed out: "Create an account to join the waitlist". Signed in: *Join the {plan} waitlist* (Student: "(monthly)" and "(yearly)"); then "You're on the waitlist for {plan} ({billing})." with *Leave the waitlist*, and "On the waitlist" on that card. Footer: "Prices in Indian rupees. Plans and prices may change before launch." One entry per user (joining another plan replaces it); 20 changes per hour (E-GEN-05). The privacy notice lists the chosen plan; it is included in Download my data and deleted with the account.

### Metrics (analytics dashboard, built in M8)

- **Metrics** (`/admin/metrics`): only for accounts listed in `ADMIN_USER_IDS` (everyone else sees "We couldn't find that."; Settings shows a "Metrics (admins)" link to admins). "Counts only, from events without meeting content." *Period* (Last 7 / 30 / 90 / 180 days). Tiles: Active users, Meetings created (sign-ups and the share of them who created a meeting), Processing success (completed, failed), Waitlist ("People who would pay (H4: 10 or more)"). Table **By week** (active users, sign-ups, meetings, completed, failed, notes viewed, exports). Count tables: meetings by source (H2) and by length, processing failures by error, exports by format, trust (AI items confirmed / edited / deleted), edits by field, feedback (share helpful), waitlist by plan; empty ones say "No data yet." Aggregates only: no user ids, hashes or content.

### Sign in with Google (AUTH-06, built in M5)

When the deployment enables it (`VITE_GOOGLE_AUTH=true` plus Google in Supabase Auth), S-01 sign-in and sign-up show "or" and *Continue with Google*. A first Google sign-in has no profile yet: every API call answers E-AUTH-09 and the app opens **Welcome** (`/welcome`): heading "Welcome to MeetWise", the E-AUTH-09 text, "Your name" (required, prefilled from the Google account name, same rules as sign-up), the same checkboxes as sign-up ("I am 18 or older", "I have read the Privacy Notice") and *Continue* (disabled until the name is filled and both are ticked); the profile is created with that display name and the user lands on the dashboard.

### Record in the browser (ING-08, built in M7)

On the Audio tab of S-04: *Record in the browser* with the hint "Recording stays in this tab until you upload it. Everyone being recorded must know." While recording: "● Recording mm:ss" (status) and *Stop recording*; recording stops by itself at the length limit. The result (WebM/Opus in Chrome and Firefox, MP4 audio in Safari) becomes the selected file and goes through the same checks, consent box and upload. Microphone refused: "MeetWise can't use your microphone. Allow it in your browser's site settings, or upload a file." The server accepts `.webm` only when extension, MIME type (`audio/webm`, `video/webm`) and the EBML signature agree; its duration is checked from the transcription result (DD-05). Permissions-Policy allows the microphone for the app's own origin only.

### Privacy notice, terms and grievance contact (PRV-04, built in M7 as drafts)

`/privacy` (version v0.3 since M8 added download-my-data and the waitlist plan; stored at sign-up as `privacy_notice_version`) has sections What we collect, Why, Who processes it (AssemblyAI and Google per the provider notice; Supabase, Render, Vercel, Resend; may be outside India), How long we keep it, People in your meetings, Your rights, Security and incidents, Grievance contact. `/terms` covers responsibilities (18+, participants' consent, lawful use, account security), AI-generated notes (no warranty), your content, suspension and changes, contact. Sign-up adds "By creating an account you agree to the Terms of use." Settings has "Privacy and terms" with both links and the grievance contact. The grievance contact comes from `VITE_GRIEVANCE_NAME` / `VITE_GRIEVANCE_EMAIL`; until set: "The grievance officer and contact address will be published here before launch." Both texts are drafts for the owner's legal review.

### Email reminders (ENG-01, built in M7)

- **Digest:** at 08:00 IST (worker; at most once a day per person) to people with tasks due today or overdue — their own meetings' tasks and workspace tasks linked to them — and a confirmed email address. Subject "Your MeetWise tasks for today"; body "Tasks due today or overdue:" then one line per task ("{task} (due {date}[, overdue]) - {meeting title}", at most 20), "Open MeetWise" ({app}/tasks) and "Stop these emails" (signed link). Plain text and simple HTML, no images or tracking.
- **Opt-out:** `/unsubscribe?u=&t=` (no sign-in): "Reminder emails" — "Stop the daily email about tasks due today or overdue?" *Stop reminder emails* → "You won't get reminder emails any more. You can turn them back on in Settings." Invalid link: "This link is not valid. You can turn reminder emails off in Settings."
- **Settings (S-10):** section "Email reminders" with "Email me at 8:00 (IST) when I have tasks due today or overdue" (on by default), "Saved".
- **Workspace invitations** are also emailed to the invited address when email is configured: subject "You're invited to a MeetWise workspace"; S-11 then adds "We also emailed the link to {email}." above the link.

### S-14 Meeting templates (post-M8 extension; no PRD ID yet)

- **Templates** (`/templates`, nav "Templates"): "Meeting templates" — "Create and manage custom AI extraction templates, or duplicate a built-in persona." Cards for the built-in templates ("Built-in") and the user's own ("Custom"), each with *Duplicate*; custom ones also *Edit {name}* and *Delete {name}*. Empty: "No custom templates yet" — "Custom templates guide how MeetWise summarizes and extracts decisions and tasks for a specific meeting type." Loading: "Loading templates"; error: "Couldn’t load templates."
- **Editor** (dialog "New meeting template" / "Edit template"): "Template name" (1–80 characters; "Enter a template name."), "Short description" (≤ 240; hint "Shown in the template picker when creating a new meeting."), "AI extraction focus instructions" (10–4,000; "Enter at least 10 characters of extraction instructions."), *Create template* / *Save changes*; then the toast "Created “{name}”" or "Updated “{name}”".
- **Delete:** confirm dialog — "This removes the custom template from your template picker. Existing meetings created with it keep all of their notes and remain filterable." (*Delete template*), then "Deleted “{name}”".
- **Rules:** at most 50 custom templates per user (more: E-GEN-04). A meeting's template must be built-in or one of the user's own (E-GEN-03). Custom instructions are untrusted text: they go in the user message inside `<template_focus>`, never in the system prompt; built-in guidance stays in the system prompt.

### S-12 Shared notes and S-13 Ask (built in M6)

- **Share (EXP-04, S-05 owner action *Share*):** dialog "Share read-only notes" — "Anyone with the link can read these notes until it expires: no account needed. The transcript and audio are never shared." — "Link expires after" (1 day / 7 days / 30 days) + *Create link* → read-only "Share link" + *Copy link* ("Link copied"); "Active links" with "Expires {date}" and *Turn off*. Escape or *Close sharing* closes it.
- **S-12 Shared notes** (`/s/:token`, public, `noindex`): "MeetWise · shared notes (read only)", title, date · duration · "Link expires {date}", the disclaimer in a note box (always), Overview, Key points, Decisions, Action items (owner, due, status; "(unconfirmed)" where relevant), Open questions. No transcript, evidence quotes, audio or participant list. An unusable link: "This link has expired or was turned off. Ask the person who shared it for a new one."
- **Feedback (ENG-02, under the Notes tab):** "Were these notes useful?" with toggle buttons *Useful* / *Not useful* (icon + text, `aria-pressed`), then "Anything we should improve? (optional)" (≤ 1000 characters) and *Send feedback* → "Thanks for the feedback". One rating per person per meeting; sending again replaces it.
- **S-13 Ask** (`/ask`, nav "Ask"): **Ask a question** — "Answers use only your meetings and show where they come from. AI answers can be wrong: check the sources." Field "Question" (3–300 characters) + *Ask* ("Thinking…"); the answer and **Sources** (meeting link, date, timestamp, speaker and the cited line), or "I couldn't find this in your meetings." when the excerpts do not support an answer. **Find moments by meaning** — "Describe what was said" + *Find*; matching moments, or "No matching moments." Results only ever come from meetings the user can see (own and workspaces). Limits: 30 questions and 120 searches per hour (E-GEN-05).

### S-11 Workspaces (TEAM-01..04, built in M5)

- **Workspaces** (`/workspaces`, nav "Workspaces"): intro "Share meetings with your team. Members can read the workspace's meetings and update the tasks linked to them."; list of my workspaces (name · Admin/Member · n members), or "You are not in any workspace yet."; form "New workspace name" + *Create workspace* (1–80 characters; the creator becomes admin).
- **Workspace** (`/workspaces/:id`): name, "You are an admin / a member." and a link "Meetings in this workspace" (S-07 filtered by `space`); **Members (n)** with label (display name, else the address they were invited at, else "Workspace creator"), role, and *Leave* (yourself) or *Remove* (admins). Dialogs: "Leave “{name}”?" — "You will no longer see this workspace's meetings. Your own meetings in it stay with the workspace." (*Leave workspace*); "Remove {label}?" — "They will no longer see this workspace or its meetings." (*Remove member*). The last admin cannot leave or be removed (E-GEN-04).
- **Invite people** (admins): "Invitation links work once, for the address you enter, and expire after 7 days. Send the link to the person yourself." Field "Email address" + *Create invitation link* → read-only "Invitation link" + *Copy link* ("Link copied"). Open invitations (address · expires {date}) with *Revoke*. Members + open invitations ≤ 20. *(Email delivery of invitations arrives with the M7 email sender; until then the admin shares the link.)*
- **Join** (`/invite/:token`, after sign-in): "You were invited to a MeetWise workspace. Members can read its meetings and update the tasks linked to them." *Join workspace*. Any unusable invitation (unknown, used, expired, revoked, another address, workspace full) shows "This invitation can't be used. It may have expired or been used, or it was sent to a different email address."
- **Space at upload (TEAM-03):** S-04 shows "Space" (Personal (only you) / {workspace} (workspace)) when the user has a workspace, hint "Workspace members can read the meeting; only you can edit it."
- **Workspace meetings (TEAM-02):** S-05 shows a badge with the workspace name; for members who are not the owner it adds "· read only" and hides every editing control (notes, decisions, tasks, transcript, speakers, regenerate). Delete is shown to the owner and to workspace admins. The owner of a personal meeting gets *Move to workspace* (dialog "Move to a workspace?" — "Members of the workspace will be able to read this meeting. You stay its owner. A meeting can't be moved back to Personal." — field "Workspace", *Move meeting*).
- **Linked member (TEAM-04):** in S-06 for workspace meetings, "Linked member" (Not linked / members) with hint "The linked member sees this task in Tasks and can update its status." The linked member sees the task in S-08 and on the dashboard counts, and may change only its status.

### Shared interface text (UI overhaul, 2026; every screen)

- **Footer of sign-in and public pages:** *Privacy notice*, *Terms of use*, *Plans and pricing*, *Source code (AGPL-3.0)*. The source link opens the code of the running version (`VITE_SOURCE_URL`, AGPL-3.0 section 13); Settings "Privacy and terms" lists it too.
- **Errors in a page:** "Something went wrong." — "This page couldn’t be shown. Reload it, or go back to your dashboard. Your meetings are safe." with *Reload page*; S-03 "The dashboard couldn’t load."; S-05 "This meeting couldn’t load."
- **S-10 Appearance:** section "Appearance", theme System / Light / Dark, hint "Applies to this browser."
- **S-05:** review progress "{n} of {m} items checked"; evidence actions *Show in transcript* and *Play from {mm:ss}* (the media player seeks there); "Original wording: …" on edited items; *More actions*; dialog "Move to a workspace?".
- **Follow-up email (S-05, More actions):** "Draft a follow-up email", "Drafting the email", "Draft ready. Email sending is off on this server, so copy the draft instead.", "Email draft copied to the clipboard.", "Separate email addresses with commas."
- **S-04:** sections "Recording or transcript" and "Names and terms" ("Names help the notes assign owners. Press Enter after each name."); Space hint "Workspace members can read the meeting; only you can edit it."
- **S-01 Register:** live password hint "At least 10 characters." (same rule as the E-AUTH messages).
- **Empty states:** S-08 "Action items from your meetings appear here."; filtered lists "Try another status or due date, or clear the filters."
- **Narrow tables:** "Scroll sideways to see every column."

## 3. Processing state machine

```mermaid
stateDiagram-v2
    [*] --> draft: audio meeting created
    draft --> uploaded: file stored
    [*] --> uploaded: transcript meeting created
    uploaded --> transcribing: audio job
    uploaded --> analyzing: transcript upload skips transcription
    transcribing --> analyzing: transcript saved
    analyzing --> completed: notes validated
    transcribing --> failed: error or timeout
    analyzing --> failed: error or timeout
    failed --> transcribing: Retry (if it failed there)
    failed --> analyzing: Retry (if it failed there)
    completed --> analyzing: Regenerate
```

| From | Event | To | Side effects |
| --- | --- | --- | --- |
| — | Audio meeting created → `draft`; then file stored (or transcript meeting created) | `uploaded` | Job row created; consent timestamp saved |
| `uploaded` | Worker picks audio job | `transcribing` | Provider job submitted; `stt_job_id` saved |
| `uploaded` | Worker picks transcript job | `analyzing` | Text extracted and normalised into segments |
| `transcribing` | Provider returns transcript | `analyzing` | Segments saved; duration saved |
| `analyzing` | Valid analysis saved | `completed` | Decisions and action items rows created; cost logged |
| `transcribing` or `analyzing` | Error after retries, or timeout (STT 20 min, LLM 5 min) | `failed` | `error_code` and `error_stage` saved; user can retry |
| `failed` | User clicks Retry | Stage that failed (`transcribing` or `analyzing`) | Attempt count +1 (max 3 user retries) |
| `completed` | User clicks Regenerate | `analyzing` | Unconfirmed, unedited AI items replaced (BR-14) |

## 4. Business rules

| ID | Rule |
| --- | --- |
| BR-01 | Audio accepted only if extension, MIME type and file signature all agree on MP3, WAV or M4A (WEBM and OGG from R1) |
| BR-02 | Audio ≤ 50 MB and ≤ 60:00 duration (demo: 25 MB / 30:00); transcript files ≤ 2 MB and ≤ 120,000 characters after extraction |
| BR-03 | Files are stored as `{user_id}/{meeting_id}/{uuid}.{ext}` in a private bucket; the original name is kept only as metadata |
| BR-04 | Empty or silent audio (transcript < 20 words) → `failed` with E-STT-03 |
| BR-05 | The consent checkbox is required; its UTC timestamp and the notice version are stored |
| BR-06 | A user can have at most 2 meetings processing at once (R0); others queue (durable `jobs` queue; plus a global limit of 4 per worker) |
| BR-07 | Meeting date ≤ today + 1 day; used as the anchor for resolving relative dates |
| BR-08 | Relative due dates ("Friday", "next week") become an ISO date only if exactly one calendar date fits after the meeting date; otherwise due_date=null, due_date_text keeps the words, needs_review=true |
| BR-09 | Owner is set only when a person is explicitly assigned or volunteers ("Ravi will…", "I'll do it" with a known speaker); otherwise null plus needs_review |
| BR-10 | "We should…", "maybe…" and other suggestions are never decisions; they can become open questions |
| BR-11 | Each decision and action item needs evidence that matches the transcript (similarity ≥ 0.85) or it is flagged needs_review (AI-12) |
| BR-12 | Confidence: high = explicit owner, date and commitment; medium = one field inferred; low = unclear commitment. Low items always have needs_review=true |
| BR-13 | Status values: pending, in_progress, completed only; new AI items start pending |
| BR-14 | Regenerate replaces only AI items that are unconfirmed *and* unedited; confirmed or edited items are kept and de-duplicated by text similarity ≥ 0.9 |
| BR-15 | Overdue = due_date < today (IST) and status ≠ completed |
| BR-16 | Deleting a meeting deletes its rows (cascade) and storage objects; the job is logged in `deletion_log` without content |
| BR-17 | Audio is deleted by the retention job when `processed_at + retention_days` passes; transcript and notes remain |
| BR-18 | Per-user monthly cap: 300 audio minutes in the pilot (R2); the cap is checked before processing starts |
| BR-19 | Transcript text is never interpreted as instructions; it is passed between delimiters, with an explicit rule in the system prompt (tab 15) |
| BR-20 | Exports include the AI disclaimer whenever any included item is unconfirmed |

**Date-resolver rules (BR-08, implemented in `services/date_resolver.py`)** — anchor = meeting date:
- "today" → anchor; "tomorrow" → anchor + 1.
- "(by|on|this) <weekday>" → the next date with that weekday strictly after the anchor (if the anchor is that weekday, take +7 days only if the text says "next"; plain weekday on the same day → ambiguous → null + review).
- "next <weekday>" → ambiguous in Indian English usage → null + needs_review (keep the text).
- Explicit calendar dates ("12 November", "Nov 12", "12/11") → that date in the anchor's year, or next year if already past by more than 30 days; numeric dd/mm vs mm/dd ambiguity → assume dd/mm (India), flag needs_review if both readings are valid and differ.
- Everything else ("next week", "soon", "end of month", "sometime") → null + needs_review.

## 5. Error and message catalogue

| Code | When | User message | Action offered |
| --- | --- | --- | --- |
| E-AUTH-01 | Wrong email or password | "Email or password is incorrect." | Try again; Forgot password |
| E-AUTH-02 | Email not verified | "Please verify your email first." | Resend link |
| E-AUTH-03 | Rate-limited | "Too many attempts. Try again in a few minutes." | — |
| E-AUTH-04 | Missing, invalid or expired session token (API 401) | "Your session has expired. Please sign in again." | Sign in |
| E-AUTH-05 | Two-step verification is on but this session has not passed it (API 403) | "Enter the code from your authenticator app to continue." | Enter code (`/mfa`) |
| E-AUTH-06 | Password found in a known data breach (sign-up, password change) | "This password has appeared in a data breach. Choose a different one." | Choose another password |
| E-AUTH-07 | Tab session idle for 30 minutes (signed out in the browser, RR-7) | "You were signed out after 30 minutes without activity." | Sign in |
| E-AUTH-08 | Wrong or expired two-step verification code | "That code didn't work. Check your authenticator app and try again." | Try again |
| E-AUTH-09 | Google sign-in (AUTH-06) before the 18+ and privacy-notice confirmation (API 403) | "Confirm your age and accept the Privacy Notice to finish setting up your account." | Welcome step (`/welcome`) |
| E-UPL-01 | Unsupported type | "This file type isn't supported. Use MP3, WAV or M4A audio, MP4, WebM, MOV or MKV video, or a TXT, DOCX, VTT or SRT transcript." | Choose another file |
| E-UPL-02 | Too large | "This file is larger than 50 MB." (use the configured limit) | Compress or trim; upload a transcript |
| E-UPL-03 | Too long | "Recordings can be up to 60 minutes." (use the configured limit) | Trim the recording |
| E-UPL-04 | File content doesn't match its type, or is corrupted | "We couldn't read this file. It may be damaged." | Re-export the file |
| E-UPL-06 | Malware scan found a threat (optional scanning, RR-5) | "This file was blocked by our malware scan." | Use a different file |
| E-UPL-05 | Monthly audio-minute cap reached (BR-18; API 429; checked at upload and before processing) | "You've used this month's processing minutes. They reset on {reset}." (date of the 1st of next month, IST) | Wait for the reset; transcripts and pasted text still work |
| E-STT-01 | Provider error after retries | "Transcription failed because of a service problem." | Retry |
| E-STT-02 | Timeout | "Transcription is taking too long." | Retry |
| E-STT-03 | No speech detected | "We couldn't detect speech in this recording." | Check the file |
| E-AI-01 | Invalid output after repair retries | "We couldn't generate notes this time." | Retry |
| E-AI-02 | Provider rate limit or outage | "The AI service is busy. We'll retry automatically." | Auto-retry with backoff, then Retry |
| E-AI-03 | Transcript too short (< 50 words) | "There isn't enough conversation to summarise." | — |
| E-GEN-01 | Unexpected server error | "Something went wrong. Reference: {request_id}." | Retry; Contact support |
| E-GEN-02 | Unknown resource, or one the user does not own (API 404) | "We couldn't find that." | Back to dashboard |
| E-GEN-03 | Request fails validation (API 422; field names only, no values) | "Some details are missing or invalid. Check them and try again." | Fix the fields |
| E-GEN-04 | Action not allowed in the current state (e.g. Retry when not failed, retry limit reached), or the malware scanner is unavailable while scanning is on (API 503, fails closed) | "This can't be done right now." | — |
| E-GEN-05 | Rate limit on cost-bearing actions (API 429; uploads 20/h, retries 10/h, regenerations 10/h, searches inside meetings 600/h per user) | "Too many requests. Try again in a few minutes." | Wait (Retry-After) |

**Auth emails** (DD-06; templates in `supabase/templates/`, plain HTML without images or tracking; sender "MeetWise"):

| Email | Subject | Body |
| --- | --- | --- |
| Sign-up confirmation | "Confirm your MeetWise account" | Heading "Confirm your email". "Click the button below to confirm your email address and start using MeetWise." Button "Confirm my email". "Or paste this link into your browser:" + link. "This link expires in 1 hour. If you didn't create a MeetWise account, you can ignore this email." Footer "MeetWise · evidence-backed meeting notes". |
| Password reset (AUTH-03) | "Reset your MeetWise password" | Heading "Reset your password". "Someone asked to reset the password for your MeetWise account. Click the button below to choose a new one." Button "Choose a new password". "Or paste this link into your browser:" + link. "This link expires in 1 hour and works once. If you didn't ask for this, ignore this email; your password stays the same." Same footer. |

**Informational messages** (not errors; shown as notices): sign-up pending verification "Check your inbox to verify your email."; password-reset request "If an account exists for that email, we've sent a link to reset your password. It expires in 1 hour."; invalid reset link "This reset link is invalid or has expired. Request a new one."; after a reset "Your password has been changed. Sign in with your new password."; after account deletion "Your account and all its meetings, notes and files have been deleted."

## 6. Export format (PDF and Markdown)

```markdown
# {Title}
**Date:** {meeting_date} · **Duration:** {mm:ss} · **Participants:** {names or "Not listed"}

## Overview
{overview}

## Key points
### {topic}
- {point}

## Decisions
1. {decision} — _"{evidence}"_ ({mm:ss})

## Action items
| Task | Owner | Due | Status |
|---|---|---|---|
| {task} | {owner or "Not specified"} | {date or original words or "Not specified"} | {status} |

All AI and user text in the export is flattened to one line and Markdown/HTML syntax is escaped (no live links, images or HTML).

## Open questions
- {question}

---
_MeetWise generates automated meeting notes and task suggestions. AI output may contain omissions or errors. Please review the transcript, decisions, owners and deadlines before relying on or sharing the notes._
```
