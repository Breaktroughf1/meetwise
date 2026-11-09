---
description: Self-review the current diff against specs, security rules and the Definition of Done
---
Review the current uncommitted diff (`git diff` and new files) as a strict senior reviewer:

1. Correctness vs the acceptance criteria of the task's PRD/FSD items (cite IDs).
2. Security: auth + ownership on every endpoint (404 for others), RLS for new tables, storage paths under `{user_id}/`, input validation, no secrets, no transcript/notes/emails in logs, AI text rendered as plain text.
3. AI faithfulness: nothing fills owner/due date without evidence; date logic only in `date_resolver.py`; evidence verified.
4. Error handling uses FSD error codes; failure states recoverable (Retry).
5. Tests: do they actually assert the acceptance criteria? Missing edge cases?
6. Code quality: naming, dead code, duplicated logic, unnecessary dependencies (licence?).

Output a numbered list of findings with severity (P1–P4) and a concrete fix for each. Do not change code unless I ask.
