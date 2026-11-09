---
description: Start a planned task (e.g. /task D-08) — read specs, plan, wait for approval, then implement with tests
---
Task: $ARGUMENTS

1. Find this task in `docs/demo/00-mvp-demo-plan.md` (D-xx) or `docs/16-claude-code-kickoff.md` (T-xx), and its GitHub issue if one exists.
2. Read the referenced spec sections in `docs/06-prd.md`, `docs/07-fsd.md`, `docs/08-technical-design.md` and the matching test cases in `docs/14-test-and-ai-evaluation.md`. Re-read `CLAUDE.md` rules.
3. Reply with a short PLAN: files to create/change, data/API changes, tests to write, anything in the "CUT" column you would need (if so, ask), and open questions.
4. STOP and wait for my approval before editing files.
5. After approval: write tests first for core logic, implement, run lint/type/tests and fix failures.
6. Finish with the 5-part summary from CLAUDE.md and append one line to `docs/devlog.md`.
