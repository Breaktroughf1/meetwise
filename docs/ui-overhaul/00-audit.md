# UI/UX overhaul · Phase 0: recon and audit

Branch `ui/overhaul` (from `develop` at `b53624f`). No application code changed in this phase.
Baseline screenshots: `docs/ui-overhaul/before/` (37 screens and states × desktop 1440 px and mobile
390 px, light only: the app has no dark mode). Capture log: `before/_capture-log.txt`.

## Assumptions: product, audience, platform

- **Product:** MeetWise turns meeting recordings and transcripts into evidence-backed notes
  (overview, key points, decisions, action items with owner, due date and status, open questions).
  Its promise is trust: every item quotes the transcript, and unknown owners or dates are flagged
  *Needs review*, never invented. Secondary jobs are following up on tasks (My Tasks, reminders),
  team spaces, sharing and search.
- **Audience:** Indian college project teams and small-team leads (final-year capstone groups,
  supervisors). Evidence: pricing in ₹ with a Student plan, IST reminder times, DPDP grievance contact,
  18+ gate, the sample "Capstone sprint planning" meeting. English UI. Users are not designers; many
  will check tasks and record on a phone, and review and edit notes on a laptop.
- **Platform:** a responsive web app (React 19 SPA, Vite, Tailwind CSS v4), deployed to Vercel, used
  in desktop and mobile browsers. It is **not** native, Flutter, Tauri or Electron, so `/apple-hig`
  does not apply to Phase 0 under the brief. `/apple-design` will still guide motion from Phase 1.
- **Most-used flow** (the order for Phase 4): sign in → dashboard → new meeting → processing → meeting
  notes (review, confirm, edit) → My Tasks.

## Skills availability

| Skill | Status |
| --- | --- |
| `/better-interface`, `/design-review`, `/apple-design`, `/apple-hig` | Installed |
| `/better-accessibility`, `/better-layout`, `/better-typography`, `/better-colors`, `/better-ui`, `/better-writing` | **Missing**: their domains are marked *Not reviewed* wherever a phase depends on them |
| `/variant`, `/state-machine`, `/break`, `/review-animations` | **Missing**: those steps will be marked *Not reviewed* unless installed |
| Optional `/copywriting`, `/cro`, `/onboarding`, `/signup`, `/pricing`, `/paywalls` | **Missing** |

`/better-interface` routes every domain to the six missing `better-*` skills, so its run produced
coverage *Not reviewed* for all six domains and no domain findings. Its verification step (the
project's own checks) did run; see "Checks run" below. `/design-review` ran on the screenshots
(without its usage ping and Pro mode, which send data to an outside service and were not approved).

## Screen inventory

| # | Screen | Route | Area | States captured |
| --- | --- | --- | --- | --- |
| 1 | Sign in | `/login` | Auth | default, wrong password |
| 2 | Create account | `/register` | Auth | default |
| 3 | Reset password / set new password | `/reset`, `/reset/update` | Auth | request form |
| 4 | Two-step code | `/mfa` | Auth | not captured (needs an enrolled factor) |
| 5 | Welcome (Google sign-up step) | `/welcome` | Auth | not captured (Google only) |
| 6 | Dashboard | `/` | App | empty with first-run guide, populated |
| 7 | Meetings | `/meetings` | App | empty, list, search inside meetings |
| 8 | New meeting | `/meetings/new` | App | audio (default), paste text, invalid form |
| 9 | Processing | `/meetings/:id` while running | App | not captured (the offline fake provider finishes in under a second) |
| 10 | Meeting: notes | `/meetings/:id` | App | sample, long title |
| 11 | Meeting: transcript | tab | App | untimed transcript |
| 12 | Export dialog, Share dialog, Follow-up dialog, task drawer, delete confirm | overlays | App | each opened; Follow-up **crashes** the app |
| 13 | My Tasks | `/tasks` | App | empty, list |
| 14 | Ask | `/ask` | App | default |
| 15 | Workspaces / workspace | `/workspaces`, `/workspaces/:id` | App | empty, list, detail with invite |
| 16 | Accept invite | `/invite/:token` | App | invalid link |
| 17 | Settings | `/settings` | App | default |
| 18 | Metrics (admins) | `/admin/metrics` | App | non-admin (not found) |
| 19 | Pricing | `/pricing` | Public | signed out, signed in |
| 20 | Shared notes | `/s/:token` | Public | valid, invalid |
| 21 | Privacy notice, terms | `/privacy`, `/terms` | Public | default |
| 22 | Unsubscribe | `/unsubscribe` | Public | invalid link |
| 23 | Not found | `*` | App | default |

**Flows:**
- **Auth:** register → confirm email → dashboard; sign in → optional two-step code; reset password.
- **Capture:** new meeting (upload, record, paste) → processing → notes.
- **Review:** confirm, edit or delete decisions and tasks; edit sections; edit the transcript; rename speakers; regenerate.
- **Out:** export, share link, follow-up email.
- **Follow-through:** My Tasks, email reminders.
- **Team:** create a workspace → invite → accept → shared meetings.
- **Find:** search, Ask.
- **Account:** settings, download my data, delete account.
- **Public:** pricing waitlist.

**Where styles live today:** utility classes inline in every component (66 non-test `.tsx` files). The
shared pieces are:

- `src/components/ui.tsx`: Button (4 variants), TextField, Checkbox, Alert
- `src/components/badges.tsx`: status chips
- `src/components/ConfirmDialog.tsx`, `src/components/Tabs.tsx`, `src/components/Spinner.tsx`
- `src/components/AppShell.tsx`: navigation

`src/index.css` holds only the focus outline and the print rules. There is no token layer and no
dark mode: 395 raw Tailwind palette classes in 55 distinct values (slate 268, indigo 69, red 26,
emerald 16, …).

## Top 15 findings (merged and deduplicated)

Severity follows `/better-interface` (HIGH, MEDIUM, LOW). The 🔴/🟠/🟡 marks are `/design-review`'s.

| # | Sev | Finding | Evidence (`file:line`, screenshot) | Direction for the fix |
| --- | --- | --- | --- | --- |
| 1 | HIGH 🔴 | **Draft Follow-up crashes the whole app to a white page.** The dialog injects server-built HTML with `dangerouslySetInnerHTML`, which the Trusted Types CSP blocks (`requires 'TrustedHTML'`). No error boundary catches it. The server interpolates titles, decisions, tasks and owners into that HTML without escaping, and emails the same HTML. This also breaks CLAUDE.md rule 4 and fails `pnpm lint`. | `features/meetings/FollowUpDialog.tsx:129`; `backend/app/api/meetings.py:1302–1324`; `main.tsx` (no boundary); `before/25-meeting-followup-dialog--*.png` | **Needs your decision (API change):** return plain text or structured fields and render them as text; escape the email HTML. UI side: add an app-level error boundary with a recovery path. |
| 2 | HIGH 🔴 | **Mobile navigation hides Settings.** Six equal tabs in a fixed bottom bar overflow at 390 px; "Settings" is clipped at the edge, and it will be worse at 320 px. | `components/AppShell.tsx:8–14, 47, 58`; `before/14-dashboard--mobile.png` | Bottom bar with 4–5 destinations plus a "More" sheet (Workspaces, Settings, account and sign out); 44 px targets. |
| 3 | HIGH 🔴 | **Tables hide columns past a horizontal scroll edge with no cue.** On mobile, Action items lose Status, Review and Confirm; My Tasks loses Due and Status; Metrics tables scroll too. | `features/meetings/ActionItemsSection.tsx:129` (`min-w-[640px]`); `features/tasks/TasksPage.tsx:117` (`min-w-[720px]`); `features/admin/MetricsPage.tsx:71`; `before/20-…--mobile`, `28-tasks--mobile` | Below `md`, render each row as a stacked card (task, owner, due, status, review, actions); keep tables on wide screens. |
| 4 | HIGH | **No design tokens or dark mode; everything is hard-coded.** 395 raw palette classes, a focus ring hard-coded to `indigo-600`, Button variants as literal class strings, and native checkboxes and radios in browser blue. This is a systemic consistency failure. | `index.css:4–7`; `components/ui.tsx:6–12, 87`; `features/settings/RetentionSection.tsx:36`; `before/32-settings--desktop.png` | Phase 1–2: one `@theme` token source (semantic colours for light and dark, type, space, radius, elevation, motion); primitives consume only tokens. |
| 5 | HIGH 🟠 | **Primary buttons stay disabled until the form is valid, with no reason given.** New meeting stays disabled with consent ticked; the transcript minimum length is never stated. Sign in and Delete account behave the same way, so users can't tell what's missing. | `features/meetings/NewMeetingPage.tsx:157`; `features/auth/LoginPage.tsx:118`; `before/19-new-meeting-errors--mobile.png`, `01-login--desktop.png` | Keep the button enabled; on submit, validate, focus the first invalid field and show every message. Show length rules up front. |
| 6 | MEDIUM 🟠 | **The meeting header has six equal-weight actions and no primary.** Export, Draft Follow-up, Share, Regenerate, Move and Delete wrap into ragged rows; Delete is plain text next to Move. | `features/meetings/MeetingActions.tsx:56–90`; `before/21-meeting-long-title--desktop.png`, `20-…--mobile` | One primary (Share or Export), the rest in an overflow menu; Delete in a danger section of that menu. |
| 7 | MEDIUM 🟠 | **Five hand-rolled overlays, each with its own scrim, z-index and focus handling.** ConfirmDialog, Export, Share, Follow-up and the task drawer. On mobile the "drawer" is a full-width panel with no sheet affordance. | `components/ConfirmDialog.tsx:34`; `features/meetings/ExportDialog.tsx:71`; `features/sharing/ShareDialog.tsx:40`; `features/meetings/FollowUpDialog.tsx:67`; `features/meetings/ActionItemDrawer.tsx:78`; `before/26-…--mobile.png` | One Dialog primitive and one Sheet primitive (bottom sheet on mobile, side sheet on desktop); delete the copies. |
| 8 | MEDIUM 🟠 | **The notes view is noisy where users spend the most time.** Each decision shows Confirm, Edit and Delete on two rows. Each section's Edit sits alone on a line below its heading. The evidence link renders as a monospace "(transcript)". | `features/meetings/NotesEditors.tsx:92–110`; `features/meetings/Evidence.tsx:39`; `before/21-meeting-long-title--desktop.png` | Inline row actions (confirm as the primary, a menu for the rest), Edit in the section header, the evidence quote as the link itself. |
| 9 | MEDIUM 🟠 | **Inconsistent icons.** Emoji (⬇ ✉ 🔗 ℹ️ 👍 ⏰ ⚙️) mixed with Unicode glyphs (▦ ☰ ✓ ? ◇ ✎ ↻). These render differently on each OS; "?" is the Ask icon. | `components/AppShell.tsx:9–14`; `features/meetings/MeetingActions.tsx:59–85`; `components/badges.tsx` | One inline SVG icon set at one stroke width (adding a library needs your OK under rule 5; otherwise ~20 hand-made SVGs). |
| 10 | MEDIUM 🟠 | **Stacked, identical info banners.** The sample note and the AI disclaimer use the same blue box, one above the other; the privacy box sits in the middle of the New meeting form. The disclaimer loses its weight. | `features/meetings/MeetingPage.tsx:131, 151`; `features/meetings/NewMeetingPage.tsx` (privacy box); `before/20-meeting-notes--*.png`, `17-new-meeting--desktop.png` | One quiet notice style; the disclaimer attached to the AI content; privacy text next to the consent checkbox. |
| 11 | MEDIUM | **Spinners where the content shape is known** (14 places): dashboard, lists, meeting and tasks. | `<Spinner` in `pages/DashboardPage.tsx`, `pages/MeetingsPage.tsx`, `features/meetings/MeetingPage.tsx`, `features/tasks/TasksPage.tsx`, … | Skeleton primitive matched to each layout. |
| 12 | MEDIUM 🟠 | **Weak action hierarchy across pages.** Settings has two solid primary buttons ("Set up two-step verification", "Download my data"); the destructive "Delete my account" is a pale pink disabled block. | `features/settings/TwoStepSection.tsx`, `features/settings/DataSection.tsx`, `features/settings/SettingsPage.tsx`; `before/32-settings--desktop.png` | At most one primary per view; secondary for settings actions; a distinct danger treatment. |
| 13 | MEDIUM 🟡 | **Mobile layout wastes the first screen.** The dashboard's three stat cards stack full-width (~95 px each), pushing meetings below the fold. New meeting's input-type control wraps labels onto two lines. | `pages/DashboardPage.tsx:44`; `features/meetings/NewMeetingPage.tsx:246`; `before/14-dashboard--mobile.png`, `19-…--mobile.png` | A compact 3-up stat row on mobile; an input-type control that fits 320 px (2×2 or icons with labels). |
| 14 | LOW 🟡 | **Untimed transcripts show "--:--" in a dedicated column on every line.** That's 27 rows of noise for pasted text. | `lib/dates.ts:26`; `features/meetings/TranscriptTab.tsx`; `before/22-meeting-transcript--desktop.png` | Hide the time column when no segment has a time. |
| 15 | LOW 🟡 | **No type scale.** 40 ad-hoc `text-xs` and `text-[10px]` uses; 10 px chips (the timestamp chip in action items); headings rely on weight alone. | `features/meetings/ActionItemsSection.tsx:162`; repo-wide `text-xs` | A 6-step scale with a 12 px minimum and tabular numerals for dates and counts. |

**Not verified in Phase 0:**
- the 320 px width and 200 % zoom (captures were at 390 and 1440)
- keyboard paths inside the overlays
- the processing screen (it finishes too fast with the offline provider)
- `/mfa` and `/welcome`

These go into the Phase 2–4 checks.

## What's good and should be kept

- **Trust UX:** evidence quotes under every decision and task, *Needs review* and *Not specified*
  with icon plus text (never colour alone), confirm and Confirm all, the AI disclaimer, and all AI text
  rendered as plain text (except the Follow-up dialog, finding 1).
- **Accessibility basics that already pass:** every axe check passes (14 unit tests and the browser run on 10 screens);
  all fields have labels, focus is visible, and the dialogs have names.
- **Copy:** user-facing text and error messages come from the FSD catalogue (`lib/messages.ts`) and
  are specific and human ("Enter a title.", the typed-DELETE account deletion, the sample note).
- **Structure:** feature folders, a single API module, TanStack Query; the first-run guide and the
  sample meeting; print-to-PDF styles; the empty states that already exist (dashboard, tasks).

## Checks run

| Check | Result |
| --- | --- |
| `pnpm typecheck` | pass |
| `pnpm lint` | **fail**: 1 error, `FollowUpDialog.tsx:129` (finding 1) |
| axe unit tests `src/features/a11y.test.tsx` | 14/14 pass |
| `node e2e/a11y.cjs` (browser axe on the running stack) | no violations |
| Browser console, opening Draft Follow-up | `pageerror: Failed to set the 'innerHTML' property … requires 'TrustedHTML'` |
