# UI/UX overhaul · Phase 1: design direction and tokens

Branch `ui/overhaul`. No application screens changed in this phase. Lucide (`lucide-react` 1.77.0,
ISC, tree-shaken per icon) was added on your OK; the follow-up API fix from the audit is merged
(`develop` 263218b).

## Direction: "The receipt"

**Thesis.** MeetWise sells one thing other note-takers don't: you can check it. So the interface
should read like a well-kept document with its receipts attached, not like a dashboard. Use calm warm-paper
surfaces, one ink-blue action colour, and plain, confident type. Every AI-written item visibly hangs off
the line it came from. Structure comes from typography and spacing rather than boxes, colour is
reserved for meaning, and motion is quiet: things respond on press and settle without bounce.
Users should feel in control and able to trust, check and correct what the AI wrote, quickly, on a
laptop between classes or on a phone after the meeting.

**Signature element: the receipt rule.** Each decision and task carries its source quote, set in
a system serif, hanging off a 2 px vertical rule in the evidence colour, with the speaker, turn and a "Show
in transcript" link. When the item needs review (unknown owner or date, or an unmatched quote), the
rule turns **dashed** and warm, and the item shows a "Needs review" chip. Shape, colour and text all
carry the state. The same rule appears in exports, share pages and Ask answers' sources, so the
brand is the evidence itself. The logo mark echoes it (a rule inside a square).

**We will deliberately avoid:**
- the default Tailwind indigo-on-slate look
- gradients, glassy hero panels and "AI sparkle" icons
- cards inside cards, and a box around every section
- emoji as icons
- pill soup (a chip only where it states a state)
- more than one solid primary button per view (variant C bends this; see below)
- bouncy or decorative motion
- colour-only status
- a centred-modal-for-everything habit on mobile (sheets instead)

## Tokens

Proposal file: `docs/ui-overhaul/variants/tokens.css`. Phase 2 moves it to
`frontend/src/styles/tokens.css` as the only token source (Tailwind v4 `@theme`).

### Semantic colours (light / dark)

| Token | Light | Dark | Role |
| --- | --- | --- | --- |
| `canvas` | `#F6F5F2` | `#141311` | App background (warm paper) |
| `surface` | `#FFFFFF` | `#1C1B18` | Cards, sheets, inputs |
| `sunken` | `#EEECE7` | `#252320` | Wells, hover, segmented tracks |
| `border` | `#DCD8D0` | `#36332E` | Decorative dividers only |
| `border-strong` | `#8F887D` | `#7D766B` | Input and control borders |
| `text` / `text-muted` | `#1B1A18` / `#5A554D` | `#EEEBE5` / `#ABA59B` | Text |
| **`accent`** (+ `hover`, `on-accent`) | `#2141C4` | `#93A5FF` | The single action colour: primary, links, focus |
| **`evidence`** | `#0B6E6C` | `#5CC8C4` | The receipt rule and transcript links |
| **`success`** (+ `bg`) | `#1C6E45` / `#E3F3EA` | `#6CCB97` / `#163223` | Confirmed, notes ready |
| **`warning`** (+ `bg`) | `#7A4F00` / `#FBEFD3` | `#EDBE5A` / `#35290F` | Needs review |
| **`danger`** (+ `bg`) | `#B02318` / `#FCEAE8` | `#FF8E85` / `#3A1A17` | Overdue, delete, errors |

Five semantic colours (accent, evidence, success, warning, danger) on a neutral ramp. Dark is its own
set of steps, not an inversion. `prefers-contrast: more` promotes borders to `border-strong` and muted
text to full text colour.

**Measured contrast** (WCAG 2.x, computed by script; AA needs 4.5:1 for text and 3:1 for UI):

| Pair | Light | Dark |
| --- | --- | --- |
| text on canvas / surface / sunken | 15.95 / 17.39 / 14.73 | 15.61 / 14.48 / 13.17 |
| muted on canvas / surface / sunken | 6.78 / 7.39 / 6.26 | 7.59 / 7.04 / 6.41 |
| accent on surface / canvas | 8.02 / 7.36 | 7.44 / 8.02 |
| on-accent on accent / accent-hover | 8.02 / 10.35 | 7.86 / 10.34 |
| evidence on surface | 6.07 | 8.62 |
| success / warning / danger on their bg | 5.43 / 6.24 / 5.83 | 7.02 / 8.21 / 7.06 |
| danger on surface | 6.78 | 7.76 |
| border-strong on surface / canvas (controls) | 3.51 / 3.22 | 3.83 / 4.13 |
| focus ring on canvas / surface | 7.36 / 8.02 | 8.02 / 7.44 |

All pairs pass AA; most pass AAA for body text.

### Type

System UI font, with no web-font download (a fast first paint on phones and campus Wi-Fi). Quotes use the
system serif stack (Iowan Old Style, Charter, Georgia), timestamps use mono, and counts and dates
use tabular numerals. Six steps with a 12 px floor; tracking tightens as size grows.

| Role | Size / line-height | Tracking | Use |
| --- | --- | --- | --- |
| `display` | 32 / 38 | −0.022em | Page title |
| `title` | 24 / 30 | −0.015em | Section heading |
| `heading` | 18 / 24 | −0.005em | Card and subsection heading |
| `body` | 16 / 24 | 0 | Body, notes, quotes |
| `small` | 14 / 20 | 0 | Controls, meta, tables |
| `caption` | 12 / 16 | +0.01em | Chips, sources |

Weights: 400, 500, 600. Reading measure is capped at about 68–72 characters for overview and notes.

### Space, radius, elevation, targets, focus

- **Space:** a 4 px base: 0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64.
- **Radius:** sm 6 (chips and inputs inside groups), md 10 (buttons, inputs), lg 14 (cards, sheets), full.
- **Elevation:** `shadow-1` raised (cards), `shadow-2` popovers and menus, `shadow-3` dialogs and sheets.
  In dark mode, elevation becomes a 1 px border plus deeper shadows, because shadows barely show on dark surfaces.
- **Targets:** every interactive element is at least 44 × 44 px (`--target-min`); compact 36 px buttons keep
  a 44 px hit area.
- **Focus ring:** a 2 px solid `accent` outline with a 2 px offset on every focusable element (`:focus-visible`),
  at least 7:1 against both surfaces.

### Motion (per `/apple-design`)

| Token | Spring | Settles | Use |
| --- | --- | --- | --- |
| `spring-smooth` | damping 1.0, response 0.35 s | 520 ms | Dialogs, toasts, list insert and remove, skeleton → content |
| `spring-snappy` | damping 1.0, response 0.2 s | 300 ms | Tabs, segmented controls, chips, menus |
| `spring-sheet` | damping 0.8, response 0.3 s (1.5 % overshoot) | 410 ms | A sheet released after a drag (momentum only) |
| `press` | scale 0.97, 100 ms | — | Pointer-down feedback on buttons and rows |
| `fade` | 150 ms | — | Exits and the reduced-motion replacement |

- **Defaults:** critically damped, no bounce. Bounce appears only after a flick or drag.
- **Feedback timing:** on pointer-down.
- **What moves:** only `transform` and `opacity`.
- **Symmetry:** enter and exit follow the same path. A sheet leaves the way it came, and popovers grow from their trigger.
- **How it's built:** non-gesture motion uses CSS with the springs sampled into `linear()` easing curves (no library).
- **Reduced motion:** springs and slides become 150 ms cross-fades, and the press scale turns off (colour feedback stays).

**Decision for you (Phase 4, optional):** drag-to-dismiss sheets need an interruptible spring that
inherits the finger's velocity, which CSS can't do. Options:
- (a) add Motion (`motion`, MIT, about 15 kB for its `animate` function)
- (b) no drag gesture; sheets close by button, scrim or Escape, with CSS springs

I recommend (b) for now and (a) only if pilot users ask for it.

## Variants of the most important screen (meeting notes)

`/variant` isn't installed, so I built these by hand as static mockups on the tokens above, with the real sample
meeting content and Lucide icons. Files are in `docs/ui-overhaul/variants/` (`a-document.html`, `b-split.html`,
`c-queue.html`). Screenshots are in `variants/shots/` at 1440 and 390 px, light and dark, saved at 1× to keep the
repo light. None of the 12 shows horizontal overflow. Every variant uses the same shell:
- **Desktop:** a sidebar.
- **Mobile:** a 5-item bottom bar (Home, Meetings, Tasks, Ask, More), which fixes audit finding 2.
- **Header:** one primary (Share), Export, and a "More actions" menu for Follow-up, Regenerate, Move and Delete.
- **Notices:** one quiet AI note instead of two banners.

| | A · Document | B · Split review | C · Review queue |
| --- | --- | --- | --- |
| Idea | The notes read like a document: one centred column, sections divided by space and hairlines, no cards | Notes on the left in cards; the transcript pinned on the right, highlighting the quoted line | Starts with what needs you: progress ("6 of 8 checked"), then the review items as action cards, then the summary and checked items |
| Best at | Reading, printing and sharing; calm; works the same at every width | Checking evidence fast on a laptop (quote and source side by side) | Getting a messy meeting to "all confirmed" quickly |
| Weak at | Checking a quote means jumping to the Transcript tab | Below 1024 px the pane disappears (Notes/Transcript switch), so two layouts to maintain | Less like a document; each review card has its own primary ("Looks right"); the summary sits lower |
| Mobile | Natural single column; task facts wrap as owner, due and status lines (fixes finding 3) | A Notes/Transcript segmented switch; tasks as two-column rows | Full-width cards with large buttons; good for thumbs |
| Shots | `a-document--{desktop,mobile}-{light,dark}.png` | `b-split--…` | `c-queue--…` |

**My recommendation:** **A as the base, with B's transcript pane from 1280 px up.** A keeps the calm
document feel that the receipt thesis needs and works the same everywhere. Adding B's side pane on wide
screens gives laptop users side-by-side checking for no extra cost on mobile. C's progress line
("6 of 8 checked") could join A as a small header summary.

## Review checks for this phase

| Check | Status |
| --- | --- |
| `/better-colors` (palette and contrast) | **Not reviewed**: skill not installed. Contrast measured by script above |
| `/better-typography` | **Not reviewed**: skill not installed |
| `/variant` | **Not reviewed**: skill not installed; the variants were built by hand |
| `/apple-design` | Applied to the motion tokens |

## What Phase 2 will do once you pick

1. Move the tokens into `frontend/src/styles/tokens.css` (`@theme`) with dark mode (system setting by default
   plus a Settings toggle), `prefers-contrast` and `prefers-reduced-motion`.
2. Build the primitives on tokens only: Button, IconButton, Input, Textarea, Select, Checkbox, Radio, Segmented
   control, Chip, Receipt, Card, Dialog, Sheet, Menu, Toast, Tabs, EmptyState, Skeleton, Notice, ErrorBoundary.
3. Render every state of each primitive on a test page, screenshot it, and replace the old `components/ui.tsx`,
   `badges.tsx`, `ConfirmDialog.tsx` and the five hand-rolled overlays.
