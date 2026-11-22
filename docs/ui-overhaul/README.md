# MeetWise UI/UX overhaul

Branch `ui/overhaul`, one commit per phase and one per screen in Phase 4. Only the UI layer changed.
The one API change, the follow-up email fix from audit finding 1, was approved separately and merged
through `develop`.

| Phase | Document | Evidence |
| --- | --- | --- |
| 0 · Recon and audit | [00-audit.md](00-audit.md) | `before/`: 37 screens at 1440 and 390 px |
| 1 · Direction and tokens | [01-direction.md](01-direction.md) | `variants/`: three meeting-notes mockups |
| 2 · Foundations and primitives | [02-foundations.md](02-foundations.md) | `primitives/` (state gallery), `phase-2/` |
| 3 · Layout and navigation | [03-layout.md](03-layout.md) | `phase-3/`: adds 320 px |
| 4 · Screens | this file, [before / after](#before-and-after) | `after/` |
| 5 · Copy | [05-copy.md](05-copy.md) | proposed FSD additions |
| 6 · Final checks | [Review results](#review-results) | |

## Direction: "the receipt"

MeetWise's difference is that you can check it, so the interface reads like a calm document with
its receipts attached:
- Warm-paper surfaces, one ink-blue action colour, and plain confident type.
- Structure comes from type and space, not boxes.
- Colour is kept for meaning.
- Motion responds on press and settles without bounce.

**Signature: the receipt rule.** Every AI-written decision and task hangs its source quote, set in
a serif, off a vertical rule in the evidence colour. It carries the speaker, the time, and **Show
in transcript** / **Play from mm:ss**. When an item needs review the rule turns **dashed** and the
item gets a "Needs review" chip, so shape, colour and text all carry the state. The same rule is
used for Ask sources.

Owner choices recorded in Phase 1 and 2:
- Variant A (document) is the base.
- Variant B's transcript pane shows beside the notes from 1280 px.
- Variant C's review progress line sits in the meeting header.
- No drag-to-dismiss sheets and no motion library.

## Token reference

Only source: [`frontend/src/styles/tokens.css`](../../frontend/src/styles/tokens.css).
- Raw `--mw-*` values switch for dark mode, either from the system setting or from Settings ›
  Appearance (`data-theme`).
- They adapt to `prefers-contrast: more` and `prefers-reduced-motion`.
- `@theme inline` turns them into Tailwind utilities.
- Tailwind's default palette is switched off (`--color-*: initial`), so a stray `bg-slate-500`
  does not compile.

| Group | Utilities | Notes |
| --- | --- | --- |
| Surfaces | `bg-canvas`, `bg-surface`, `bg-sunken`, `bg-scrim` | warm paper in light mode, warm charcoal in dark |
| Text | `text-text`, `text-muted`, `text-on-accent` | every pair passes WCAG AA on every surface |
| Lines | `border-border`, `border-border-strong` | stronger with `prefers-contrast: more` |
| Action | `bg-accent`, `hover:bg-accent-hover`, `text-accent` | `#2141C4` / dark `#93A5FF` |
| Evidence | `text-evidence`, `border-evidence` | `#0B6E6C` / dark `#5CC8C4`; used only for receipts |
| Status | `success`, `warning`, `danger`, each with a `-bg` partner | always paired with an icon or text |
| Type | `text-caption` 12, `text-small` 14, `text-body` 16, `text-heading` 18, `text-title` 24, `text-display` 32 | line height and tracking built in; `font-serif` for quotes; `tabular-nums` for dates and counts |
| Shape | `rounded-sm` / `md` / `lg`, `shadow-1` / `2` / `3` | |
| Motion | `ease-spring-smooth` (520 ms), `ease-spring-snappy` (300 ms), `ease-press` (scale 0.97), `ease-exit`; `duration-(--mw-duration-*)` | springs sampled into CSS `linear()`; with reduced motion they become 150 ms fades |
| Layers | `z-(--mw-z-nav)`, `z-(--mw-z-menu)`, `z-(--mw-z-toast)` | dialogs use the native top layer |

Enforced by [`frontend/src/design-system.test.ts`](../../frontend/src/design-system.test.ts). It fails
on raw palette classes, hex colours, `[Npx]` arbitrary values, Tailwind's default text sizes and
emoji icons anywhere in `src/`.

## Primitive catalogue

Import from [`frontend/src/components/ui.tsx`](../../frontend/src/components/ui.tsx). To see every
state: run `pnpm dev`, then open `/primitives.html?theme=light|dark&open=dialog|sheet|confirm|menu|toast|focus`
(development only).

| Primitive | Use it for |
| --- | --- |
| `Button` / `IconButton` / `buttonClasses()` | primary, secondary, ghost, danger and danger-quiet buttons; 44 px (md) or 36 px with a 44 px hit area (sm); `icon`; `loading`. `IconButton` requires a `label`. Use `buttonClasses` for links styled as buttons |
| `TextField`, `TextArea`, `SelectField`, `FieldShell` | label, hint, error with icon (`aria-invalid` and `aria-describedby`), trailing slot; 16 px text |
| `Checkbox`, `RadioGroup`, `SegmentedControl` | native inputs in the brand colour, 44 px rows; the segmented control becomes 2 × 2 on narrow screens |
| `Chip` | short state labels; an icon is required |
| `Receipt`, `ReceiptAction` | evidence quotes (the signature) |
| `Card`, `SectionHeader` | raised groups; heading plus count plus actions |
| `Notice` / `Alert` | info, success, warning and danger, plus `quiet`; danger is `role="alert"` |
| `Dialog` | native `<dialog>`; `variant="sheet"` is a bottom sheet on phones and a side panel from `sm` up. `ConfirmDialog` sits on top of it as an `alertdialog` |
| `Menu` | WAI-ARIA menu button with arrow keys, Home/End and Escape, and danger items set apart |
| `ToastProvider` / `useToast` | polite announcements, at most 3, pause on hover |
| `Tabs` | WAI-ARIA tabs |
| `EmptyState`, `Skeleton`, `LoadingRegion`, `Spinner`, `Progress`, `RequirementHint`, `SuccessText` | empty, loading and progress states; live form requirements |
| `ErrorBoundary` | the app root plus an `inline` boundary per route, so a crash keeps the navigation |
| `Page`, `PageHeader`, `PublicLayout`, `BrandMark` | page width (reading or wide), title, back link, meta and actions |
| `Icon` | Lucide at stroke 1.75 in three sizes, hidden from assistive technology |

Navigation (`AppShell`):
- **Desktop:** a sidebar.
- **Phones:**
  - A top bar with the brand and New meeting.
  - A 5-tab bar: Home, Meetings, My Tasks, Ask, More.
  - The More sheet holds Workspaces, Settings, Plans and pricing, the account and Sign out.

## Before and after

Screenshots are named `NN-screen--{desktop|mobile|narrow}[-dark].png`. `before/` is the Phase 0
baseline. `after/` is this branch: 1440, 390 and 320 px in light mode, and 1440 and 390 px in dark mode.

| Screen | Before → after (desktop · mobile) | What changed |
| --- | --- | --- |
| Sign in / Register / Reset | `01`–`03`, `09` | `AuthLayout` with the brand mark. While the button is disabled, a line under it says what is missing. Live password requirements. The "keep me signed in" hint explains shared computers |
| Public pages | `04`–`08`, `34`, `35`, `37` | `PublicLayout`. Legal text at reading width. Shared notes use receipts and are labelled read-only |
| Dashboard | `10`, `14` | compact 3-up stats on phones; recent meetings as a list; skeleton loading; first-run guide as three numbered steps |
| Meetings | `11`, `15`, `16` | list rows with the whole row clickable; search and filters in one bar; content-search hits shown as quotes |
| New meeting | `17`–`19` | two cards (details, then recording or transcript). Input type as a 2 × 2 segmented control. Privacy text next to consent. While Upload is disabled, a line under it says what is missing |
| Meeting notes | `20`, `21` | document sections; the AI notice attached to the notes; "*n* of *m* items checked" progress; receipts; Export and Share, with everything else in **More actions**; transcript pane beside the notes from 1280 px |
| Transcript | `22` | time column only when the transcript is timed; search with a match count; highlighted evidence line |
| Export / Share / Follow-up / Task editor | `23`–`26`, `26b`, `27` | all on `Dialog`. The task editor is a sheet. Follow-up is plain text and no longer crashes (audit finding 1). Delete goes through More actions, then a confirmation |
| My Tasks | `12`, `28` | stacked rows instead of a 720 px table (audit finding 3); status chips with icons; inline status |
| Ask | `29` | sources shown as receipts |
| Workspaces | `13`, `30`, `31` | list rows; member chips with icons; leave and remove confirmations |
| Settings | `32` | sections as cards with one primary at most. New Appearance section (System, Light, Dark). Clear danger zone |
| Pricing / Metrics | `33`, `36` | plan cards on tokens; tables kept on wide screens with a "scroll sideways" cue |
| More sheet (phones) | `38` | new; replaces the six-tab bar that hid Settings (audit finding 2) |

Every one of the 15 audit findings is addressed. Findings 1 and 2 are covered above; 3 by the stacked
rows; 4 by the tokens and the guard test; 5 by a requirement line under every disabled primary button; 6 by
More actions; 7 by `Dialog`; 8 by receipts and inline row actions; 9 by Lucide; 10 by the quiet
notice; 11 by skeletons; 12 by one primary per view; 13 by compact stats and the 2 × 2 control; 14
by the conditional time column; 15 by the 6-step scale.

## Review results

<!-- PHASE6 -->

## Remaining polish (not blocking)

- **Sticky action bar on phones.** "Confirm" sits on each item. A sticky "*n* to check · Confirm all"
  bar on phones would shorten review.
- **Bundle size.** The main chunk is over 500 kB (Vite warning, unchanged by this work). Lazy-load the
  meeting page, PDF export and the gallery.
- **Sidebar email.** Cut off with a tooltip on desktop; the full address is shown in Settings.
- **Processing, `/mfa` and `/welcome`.** Rebuilt on primitives, but not in the screenshot set,
  because the offline provider finishes too fast and these need a TOTP secret or a fresh sign-up.
- **FSD copy.** Owner to accept or reject the proposed additions in [05-copy.md](05-copy.md),
  including "My Tasks" → "My tasks".
