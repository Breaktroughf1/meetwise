# Phase 5: interface copy

`/better-writing` is not installed in this session, so its checks are **Not reviewed**. This pass
used the project's own rules instead: CLAUDE.md rule 8 (user-facing text from FSD §5) and the
writing domain checks in `/better-interface`.

## What changed

| Where | Before | After | Why |
|---|---|---|---|
| New meeting, template names | General Meeting · Sprint Planning & Agile Review · Sales Discovery & Demo (BANT) · 1-on-1 Career & Check-in · Executive & Board Briefing | General meeting · Sprint planning or review · Sales discovery or demo · One-to-one · Executive or board briefing | Sentence case like the rest of the app. Plain words, no jargon acronym in the label. |
| New meeting, template hints | "Standard executive summary, decisions, and action items." and similar | "Summary, decisions and action items." and similar | Shorter. No serial comma, matching the rest of the copy. |
| Evidence actions | Visible "Show in transcript" with accessible name "Go to transcript at 00:48". Visible "Play from 00:48" with accessible name "Play recording at 00:48" | Accessible names start with the visible text: "Show in transcript at 00:48" and "Play from 00:48" | WCAG 2.5.3 Label in Name (axe `label-content-name-mismatch`). Voice-control users can say what they see. |
| Meeting actions | Regenerate, Move and Delete shown as separate buttons | One "More actions" menu with "Draft follow-up email", "Regenerate analysis", "Move to workspace" and "Delete meeting" | Every item is a verb plus an object, so each says what happens. |

Checked with no findings:
- No "OK", "Submit", "Yes" or "Click here" buttons.
- No exclamation marks, "Oops" or "Successfully".
- Every destructive confirm button names its action ("Delete meeting", "Remove member", "Leave workspace").
- Every loading label says what is loading.

## FSD changes

Applied on 2026-11-28, when the owner asked to close every open risk: see FSD S-08, S-14 and
"Shared interface text". The original proposal is kept below for reference.

### Original proposal

1. **S-08 name.** FSD calls the screen "My Tasks". Every other label is in sentence case, so
   propose renaming it to "My tasks" in FSD §1, S-08 and the TEAM-04 hint. The UI keeps "My Tasks"
   until the spec changes. The phone tab bar shortens it to "Tasks", just as Dashboard is "Home"
   there, because "My Tasks" does not fit at 320 px.
2. **New strings added by the overhaul.** Add these to FSD §5 (or to the screen that owns them):
   - Shell and errors:
     - "Something went wrong." with the body "This page couldn’t be shown. Reload it, or go back to your
       dashboard. Your meetings are safe." and a "Reload page" action (inline route error boundary)
     - "The dashboard couldn’t load."
     - "This meeting couldn’t load."
   - Settings S-09 Appearance: an "Appearance" section with the theme options System, Light
     and Dark, and the hint "Applies to this browser."
   - Meeting S-05/S-06:
     - "*n* of *m* items checked" (review progress)
     - "Show in transcript"
     - "Play from *mm:ss*"
     - "More actions"
     - "Move to a workspace?"
     - "Original wording: …"
   - Follow-up email:
     - "Draft a follow-up email"
     - "Drafting the email"
     - "Draft ready. Email sending is off on this server, so copy the draft instead."
     - "Email draft copied to the clipboard."
     - "Separate email addresses with commas."
   - Empty states:
     - "Action items from your meetings appear here."
     - "Try another status or due date, or clear the filters."
   - Register S-02 requirement hints: "At least 10 characters." This is the live checklist under
     the password field and uses the same rule as the existing E-AUTH message.
   - New meeting S-04:
     - Template names and hints (table above)
     - "Recording or transcript"
     - "Names and terms"
     - "Names help the notes assign owners. Press Enter after each name."
     - "Workspace members can read the meeting; only you can edit it."
   - Narrow tables: "Scroll sideways to see every column."
