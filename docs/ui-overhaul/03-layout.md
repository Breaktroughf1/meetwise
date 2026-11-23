# UI/UX overhaul · Phase 3: layout and navigation

## Navigation (one model everywhere)

- **Desktop (≥ 768 px):** a sticky left sidebar.
  - Top: the brand, then **New meeting** (the primary action), then the destinations Dashboard, Meetings, My Tasks, Ask and Workspaces.
  - Bottom: Settings, the signed-in address (truncated, full value in the tooltip) and **Sign out**.
- **Phones:**
  - A slim translucent top bar with the brand and a 44 px **New meeting** button (accessible name "New meeting").
  - A five-tab bottom bar: Home (the Dashboard), Meetings, My Tasks, Ask and **More**. More opens a sheet with Workspaces, Settings, Plans and pricing, the account and Sign out.
  - This fixes audit finding 2: Settings is no longer clipped.
- **Accessibility:**
  - One `<nav aria-label="Main">` changes form across breakpoints, so there are no duplicate landmarks or controls.
  - The current page carries `aria-current="page"` and is marked by colour plus weight, and by a raised surface on desktop.
  - "Skip to content" stays as the first focusable element.
- **Route errors:** each route renders inside an error boundary (`inline`), so a crashing screen keeps the navigation and offers Reload or Dashboard.
- **Sign-in pages (`AuthLayout`):** one column, a card from tablet width up, and a footer with Privacy notice, Terms of use and Plans and pricing.
- **Layout primitives for Phase 4:**
  - `Page`: reading, default and wide widths with consistent vertical rhythm.
  - `PageHeader`: back link, h1 (wraps, never truncates), meta line and actions that wrap under the title on narrow screens.
  - `BrandMark`: the logo.

## Fixes made while checking

- **Background:** `index.html` set a cool `bg-slate-50` on `<body>`; removed so the token canvas applies everywhere.
- **Contrast regression on the new canvas:** 15 screens used `text-slate-500` (4.4:1 there). All now use the `text-muted` token (6.8:1). The browser axe run went from 2 violations back to 0.
- **Desktop-only New meeting button:** it leaked into the phone tab bar (its own `inline-flex` beat `hidden`); it's now wrapped so it shows only on desktop.

## Evidence

- **Screenshots:** `docs/ui-overhaul/phase-3/`, 38 shots at 1440, 390 **and 320** px (including the More sheet).
- **Overflow at 320 px:** none in the shell. One screen overflows: the signed-in pricing page by 7 px, fixed with that screen in Phase 4.
- **Checks:** `e2e/a11y.cjs`, no accessibility violations; typecheck and lint pass; unit tests 134 pass (plus the
  `PrivacyPage` failure that was already on `develop`).
- **Skill checks:**
  - `/better-layout`: **Not reviewed** (skill not installed).
  - `/apple-hig`: not applicable (web app, not a desktop or native build).
