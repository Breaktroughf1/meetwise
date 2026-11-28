# Contributing to MeetWise

Thanks for helping. MeetWise turns meeting recordings into notes where every decision and action item
is backed by a quote from the transcript, and it runs fully offline. Contributions keep both promises.

## Before you start

- **Bugs and ideas:** open an issue with the templates. Search first to avoid duplicates.
- **Security problems:** never in a public issue. See [`SECURITY.md`](SECURITY.md).
- **Bigger changes:** open an issue first, so we can agree on the approach before you write code.

## Set up

Follow "Getting started" in the [README](README.md): `./meetwise up` runs the whole stack in Docker.
The specs are in `docs/`. Requirements have IDs (for example `AI-08`); screens, rules and error
messages are in `docs/07-fsd.md`.

## Rules every change follows

These come from [`CLAUDE.md`](CLAUDE.md), which applies to human and AI contributors alike.

1. **Security:**
   - every table has row-level security;
   - endpoints return 404 for resources the user does not own;
   - storage paths start with the user's ID.
2. **Privacy:** never log transcript text, notes or email addresses, and never commit secrets.
3. **AI faithfulness:**
   - code never fills in an owner or a due date the model did not return with evidence;
   - relative dates are resolved only in `services/date_resolver.py`;
   - evidence quotes are checked in `services/evidence.py`.
4. **Untrusted transcripts:**
   - transcript text stays inside `<transcript>` delimiters in the user message;
   - all AI text is rendered as plain text.
5. **New dependencies:** say why the dependency is needed and give its licence. It must be compatible
   with AGPL-3.0.
6. **Tests come in the same change.** The evidence matcher, date resolver, upload validation and output
   validation are test-first.
7. **UI work** uses the design tokens and primitives (`docs/ui-overhaul/README.md`):
   - labelled controls;
   - keyboard support;
   - status shown with text or an icon, never colour alone.

## Pull requests

- **Branch:** from `develop`, named `feat/<task-id>-slug` or `fix/<task-id>-slug`.
- **Scope:** one task per pull request.
- **Commit messages:** use [Conventional Commits](https://www.conventionalcommits.org/).
- **Checks to run before you open the pull request:**
  - Backend: `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest`
  - Frontend: `cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build`
  - UI changes: `node e2e/a11y.cjs` (0 axe violations) and screenshots at 1440 and 390 px.
- **Developer Certificate of Origin:** sign off every commit with `git commit -s`. This confirms you
  have the right to submit the work under the project's licence (<https://developercertificate.org/>).

## Licence

MeetWise is licensed under AGPL-3.0-only. By contributing, you agree that your contribution is
licensed under the same terms.
