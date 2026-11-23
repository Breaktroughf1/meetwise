# UI/UX overhaul · Phase 2: foundations

## Tokens and dark mode

- **Single token source:** `frontend/src/styles/tokens.css`, imported by `src/index.css`.
  - Raw values (`--mw-*`) switch for dark mode at the root: the system setting by default, or a forced choice with `data-theme`.
  - `@theme inline` turns them into Tailwind utilities: `bg-canvas`, `bg-surface`, `bg-sunken`, `text-text`, `text-muted`, `bg-accent`, `text-on-accent`, `border-border`, `border-border-strong`, `text-evidence`, `bg-success-bg` / `text-success`, `bg-warning-bg` / `text-warning`, `bg-danger-bg` / `text-danger`, `shadow-1..3`, `rounded-sm/md/lg`, `text-caption/small/body/heading/title/display`, `font-serif`, `ease-spring-smooth/snappy`, `ease-press`, `ease-exit`.
  - Durations and layers: `duration-(--mw-duration-smooth|snappy|press|fade)`, `z-(--mw-z-nav|menu|toast)`.
- **Adaptive media queries:** `prefers-contrast: more` (stronger borders, full-strength muted text) and `prefers-reduced-motion` (springs become 150 ms fades, press scale off).
- **Base styles:** one focus ring (2 px accent, 2 px offset), brand `accent-color` on native checkboxes, radios and progress bars, and the dialog backdrop.
- **Theme preference:** `src/lib/theme.ts` offers system, light or dark, stored per browser and applied before first paint. The Settings toggle comes in Phase 4.

## Primitive catalogue (`src/components/ui.tsx` re-exports `src/components/primitives/*`)

| Primitive | Notes |
| --- | --- |
| `Button` | primary, secondary, ghost, danger, danger-quiet; md 44 px, sm 36 px with a 44 px hit area; `icon`; `loading` keeps the label and sets `aria-busy`; press scale on pointer-down |
| `IconButton` | 44 × 44 px; `label` is required (accessible name and tooltip) |
| `TextField`, `TextArea`, `SelectField` (+ `FieldShell`) | label, optional suffix, hint, error (icon + text, `aria-invalid`, `aria-describedby`), trailing slot; 16 px text, 44 px tall |
| `Checkbox`, `RadioGroup` | native inputs in the brand colour; whole 44 px rows; hints; errors |
| `SegmentedControl` | native radios (arrow keys, one tab stop); 2 × 2 on narrow screens when there are more than 3 options; 44 px segments |
| `Chip` | neutral, accent, success, warning, danger; **icon required**, never colour alone |
| `StatusBadge`, `TaskStatusText`, `NeedsReviewChip`, `ConfirmedChip`, `EditedChip`, `NotSpecified` (`badges.tsx`) | rebuilt on `Chip` and Lucide |
| `Receipt`, `ReceiptAction` | the signature quote rule; dashed and warm when the item needs review; plain-text quote |
| `Card`, `SectionHeader` | raised surface; title + count + description + actions |
| `Notice` (+ `Alert` alias) | info, success, warning, danger, plus a `quiet` style; danger is `role="alert"` |
| `Dialog` | native `<dialog>` (focus trap and restore, Escape, inert page, scrim); `variant="sheet"` is a bottom sheet on phones and a side panel from `sm` up; enter with the smooth spring, exit along the same path; `useDialogClose()` for buttons inside |
| `ConfirmDialog` | on `Dialog` as an `alertdialog`; Cancel focused; the destructive action set apart |
| `Menu` | WAI-ARIA menu button: arrows, Home/End, Escape and Tab close and return focus, outside click closes, disabled items skipped, danger items separated; grows from its trigger |
| `ToastProvider`, `useToast` | polite live region, at most 3, 5 s auto-dismiss paused on hover, optional action, sits above the mobile tab bar |
| `Tabs` | WAI-ARIA tabs with arrows and Home/End; segmented look |
| `EmptyState`, `Skeleton`, `LoadingRegion`, `Spinner`, `Progress` | skeletons pulse only when motion is allowed; `LoadingRegion` announces one "Loading …" |
| `ErrorBoundary` | wraps the app; a crash shows "Something went wrong." with **Reload page** and **Go to dashboard** instead of a blank page (audit finding 1) |
| `Icon` | Lucide at one stroke width (1.75) and three sizes; hidden from assistive tech |

The old `components/ui.tsx` classes, `badges.tsx`, `ConfirmDialog.tsx`, `Tabs.tsx` and `Spinner.tsx` were
replaced in place, with the same props, so every screen already uses the new primitives. The four
hand-rolled overlays (Export, Share, Follow-up, task drawer) move onto `Dialog` and `Dialog variant="sheet"` in
Phase 4 with their screens.

## State gallery and checks

- **Gallery:** `frontend/primitives.html` (development only; not in the production build): `pnpm dev` → `/primitives.html?theme=light|dark&open=dialog|sheet|confirm|menu|toast|focus`.
- **Screenshots:** `docs/ui-overhaul/primitives/`, 28 in total: all states plus focus, menu, dialog, sheet, confirmation and toast, at 1440 and 390 px, in light and dark.
- **App after Phase 2:** `docs/ui-overhaul/phase-2/` (the same 37 screens as before; Draft Follow-up now opens instead of crashing).

| Check | Result |
| --- | --- |
| axe (WCAG 2 A/AA, 2.1 AA, 2.2 AA, best practice) on the gallery and on the open menu, dialog, sheet and confirmation, light and dark, 1440 and 390 | **0 violations** |
| Horizontal overflow at 390 px; page errors | none |
| Unit tests | 10 new (Button, Dialog, alertdialog, Menu keyboard, SegmentedControl, Toast, Receipt, ErrorBoundary) + theme 2; full suite 134 pass. 1 failure that was already on `develop` (`PrivacyPage.test.tsx`, copy changed in b53624f) |
| Coverage (CI minimums 75/65/70/75) | statements 77.4, branches 69.6, functions 70.4, lines 79.8 |
| `pnpm typecheck`, `pnpm lint` | pass |
| `/state-machine` | **Not reviewed**: skill not installed. States rendered by hand in the gallery |
| `/better-accessibility`, `/better-ui` | **Not reviewed**: skills not installed. axe covers part of accessibility |
