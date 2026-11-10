# 16 · Claude Code Development Kickoff

> Snapshot of the planning pack, 10 Nov 2026. **This week, follow `docs/demo/00-mvp-demo-plan.md` (tasks D-01…D-15).** The T-01…T-24 backlog below resumes on 16 Nov, starting with the demo-debt items in `docs/decisions.md`.

Claude Code writes the code; you write the specs, read every diff and merge. Rules for Claude Code live in `CLAUDE.md` at the repo root; it is loaded automatically.

## 1. Day-0 checklist

- [ ] Install Node 22 LTS, pnpm, Python 3.12, uv, Docker Desktop, the Supabase CLI, Git, and Claude Code.
- [ ] Create accounts: Supabase (project in the Mumbai region if offered), Render, Vercel, AssemblyAI, Google AI Studio with **billing enabled** (paid tier), Sentry. Optional fallback: OpenAI.
- [ ] Set spend limits: AssemblyAI and OpenAI USD 20/month; Google Cloud budget alerts at USD 10 and 25.
- [ ] Keep keys in a password manager. Never paste keys into Claude Code chats; put them in `.env` files that are git-ignored.
- [ ] Confirm the academic deadline and template (A-02, Q-01) and your institution's AI-tool policy.

## 2. Repo tooling for Claude Code (already set up)

| Path | Purpose |
| --- | --- |
| `CLAUDE.md` | Project rules, stack, commands, non-negotiables, demo focus |
| `.claude/settings.json` | Pre-approved safe commands (tests, lint, local Supabase); denies reading `.env` files, `supabase db push`, force-push, `rm -rf` |
| `.claude/commands/task.md` | `/task D-08`: read specs → plan → wait for approval → implement with tests |
| `.claude/commands/review.md` | `/review`: strict self-review of the diff |
| `.claude/commands/demo-check.md` | `/demo-check`: status against the demo Definition of Done |
| `.claude/commands/devlog.md` | `/devlog`: append today's progress |
| `.github/ISSUE_TEMPLATE/` | Task, bug and change-request templates |
| `.github/pull_request_template.md` | Definition of Done checklist |

## 3. Working loop for each task

1. **Brief:** in a fresh Claude Code session run `/task <ID>` (or paste the task brief template below). Claude Code reads the referenced spec sections first and **proposes a plan before editing**.
2. **Approve the plan:** check it against the PRD acceptance criteria and the technical design. Correct it before any code is written.
3. **Tests first** for core logic: ask for failing tests, check they express the criteria, then implement.
4. **Implement and self-check:** Claude Code runs lint, types and tests, and fixes failures.
5. **Review:** run `/review`, then read the whole diff yourself with the checklist in docs/13.
6. **Commit / PR and merge:** CI green → squash-merge → tick the issue → `/devlog`.

Tip: start a new session per task to keep context focused.

**Task brief template**

```text
Task <ID>: <title>
PRD items: <IDs>   Spec refs: docs/06-prd.md §<n>, docs/07-fsd.md <S-xx/BR-xx>, docs/08-technical-design.md §<n>
Goal: <one sentence>
Acceptance criteria:
- <copied from PRD, made testable>
Constraints: follow CLAUDE.md; <task-specific constraints>
Out of scope: <what NOT to do>
Deliver: plan first, wait for my OK; then code + tests; then summary, manual test steps, open questions.
```

## 4. Post-demo Sprint 1 backlog (16–29 Nov 2026)

Start with demo debt (DD-01…DD-07), then continue:

| ID | Task | PRD / WBS | Est. (h) |
| --- | --- | --- | --- |
| T-01 | Provider evaluation on 3 accented recordings: WER, latency, cost (spike report DL-02) | WBS 2.3 | 4 |
| T-02 | CI hardening: coverage, pip-audit, npm audit, licence check | WBS 3.1 | 2 |
| T-03 | Automated cross-user tests (API + supabase-js + storage) | AUTH-04, TC-02..04 | 4 |
| T-04 | RLS-aware DB session — **done** (as-built: `meetwise_app` login, `set local role meetwise_api`; docs/08 §3) | ADR-002 | 3 |
| T-05 | Password reset UI; email confirmation on — **done 10 Nov** (confirmation switchable, off until the pilot) | AUTH-03 | 2 |
| T-06 | Signed direct-to-storage upload with progress and cancel (DD-02) | ING-07, ADR-003 | 4 |
| T-07 | Duration check; DOCX/VTT/SRT parsers (DD-04, DD-05) — **done 10 Nov** (tinytag instead of ffprobe) | ING-03, ING-05 | 4 |
| T-08 | Durable jobs table + worker loop + sweeper (DD-01) — **done 10 Nov** | ADR-006, OPS-01 | 4 |
| T-09 | Word hints; provider fallback adapter (gpt-transcribe) | STT-05, ADR-004 | 3 |
| T-10 | Sentry with PII scrubbing — **done 10 Nov** (off without a DSN) | OPS-03 | 2 |
| T-11 | Deploy pipeline (Vercel + Render) with smoke test | WBS 3.5 | 3 |
| T-12 | Production config guard test (TC-30) | PRV-05 | 1 |

**Sprint 2 preview (30 Nov – 13 Dec):** T-13 chunking and merge (test-first) · T-14 regenerate logic (BR-14) · T-15 transcript editing with original kept · T-16 inline editing of overview/key points/decisions · ~~T-17 My Tasks page and filters~~ (done 10 Nov) · ~~T-18 meetings search and date filter~~ (done 10 Nov) · T-19 server-side PDF (ReportLab) and chat-text export · T-20 E2E suite for the R0 checklist · T-21 Gate 1 demo recording.

## 5. Guardrails for working with Claude Code

- Give it specs, not vibes: always reference IDs and paste acceptance criteria.
- Keep sessions short and focused; restart when context drifts.
- Never let it run destructive commands on production (`supabase db reset` only locally; `supabase db push` is denied in settings, so run it yourself).
- Ask it to write the commit/PR description: what changed, why, how it was tested, risks.
- Keep a record of which tasks were AI-assisted and how you verified them; you will need it for the academic report's AI-use disclosure.
