# Security audit v4 — 15 Nov 2026 (M5–M8)

Scope: everything added on `develop` after audit v3: M5 (usage cap, workspaces and invitations,
Google sign-in), M6 (semantic search and Ask, share links, feedback, analytics events), M7 (email
reminders, browser recording, privacy notice and terms, load test, uptime check) and M8 (download
my data, onboarding with a sample meeting, pricing waitlist, analytics dashboard).

## Method

Code review of each new endpoint, migration and worker job against CLAUDE.md's rules (RLS on every
table, 404 for foreign resources, no content in logs, plain-text rendering, transcript delimiters,
AI faithfulness); cross-user integration tests; the CI checks (gitleaks, pip-audit, pnpm audit,
ZAP baseline + API scan, containers non-root/read-only, axe in unit and browser tests).

## Findings

| ID | Severity | Finding | Fix |
| --- | --- | --- | --- |
| SA4-01 | Low | The sample meeting's tasks carry past due dates and would have produced daily reminder emails for every new user who opened it. | `reminder_recipients()` and the digest query skip `is_sample` meetings (migration 0017; test). |
| SA4-02 | Low | The first sample-meeting design used a bare RLS session, which skips the deleted-account and two-step (aal2) checks of the normal request session. | The endpoint uses the standard request session; a parallel-request race is handled by a unique index (test). |
| SA4-03 | Info | The bundled sample transcript initially contained the role-play script's reader notes. | Dialogue only (test). |

No high or medium findings.

## Verified controls (new since v3)

| Area | Check |
| --- | --- |
| RLS | New tables (`workspaces`, `workspace_members`, `workspace_invites`, `segment_embeddings`, `share_links`, `feedback`, `analytics_events`, `waitlist`) have RLS; browser roles have no table access; security-definer helpers have a fixed `search_path` and are granted only to the API roles. |
| Ownership | Workspace endpoints return 404 to non-members; members read workspace meetings, only owners write (admins may delete); assignees may change only the status. Invitations are single-use, hashed, 7-day, bound to the verified email. Share links are hashed tokens with expiry and revocation; the public view has no transcript, quotes or audio. |
| Search and Ask | Semantic search runs as security invoker (only visible meetings); Ask keeps excerpts inside delimiters in the user message and answers only from cited excerpts; limits 30 questions and 120 searches per hour. |
| Data export (PRV-03) | Only meetings the user owns, in the user's RLS session plus an explicit user filter; no share-link tokens (not stored), no audio; `Cache-Control: no-store`; 10 per hour. |
| Sample meeting (ENG-04) | No provider call; same evidence/owner/date checks as any meeting; owned by the user under the same RLS. |
| Waitlist (ENG-05) | Signed-in users only, one row per user (RLS to self), no payment data; the analytics event carries plan and billing only, never the note. |
| Analytics | Whitelisted properties, salted user hash, 180-day retention; the dashboard needs an allowlisted user id, returns 404 otherwise, and returns aggregates only (test asserts no ids or hashes in the response). |
| Email (ENG-01) | Unsubscribe links signed with `LINK_SECRET`; digest contains task text and meeting titles only for the recipient's own tasks; addresses never logged. |
| Browser recording (ING-08) | Microphone allowed only for the app's origin (`Permissions-Policy: microphone=(self)`); the recording goes through the normal upload validation. |
| Logs | New code logs ids, counts and codes only. |
| Dependencies | No new runtime dependencies in M7–M8. |

## Residual risks

| ID | Risk | Plan |
| --- | --- | --- |
| RR4-1 | The hosted environment is still not provisioned, so these controls have only run locally and in CI. | Owner provisions (#25), then runs the cloud checklist and `check_deploy.py`. |
| RR4-2 | The admin allowlist lives in API configuration; a wrong id gives that account aggregate metrics (no content). | Set `ADMIN_USER_IDS` to the owner's id only; review at each deploy. |
| RR4-3 | The privacy notice (v0.3) and terms are drafts. | Legal review before inviting pilot users. |
