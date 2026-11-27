# Security audit v3 — 14 Nov 2026 (M4 #51)

Scope: everything added after audit v2 (`2026-11-10-security-audit-v2.md`) on `develop`:
M1 (direct uploads DD-02, email confirmation DD-06, deploy configuration, STT-05 terms,
dependency updates incl. Kong 3), M2 (long meetings AI-08, regenerate AI-11, note editing REV-02,
transcript editing REV-05, PDF and chat export EXP-01/03) and M3 (speaker names STT-04,
full-text search HIS-03, audio retention PRV-01, accessibility checks).

## Method

Code review of every new endpoint and service against CLAUDE.md's rules (RLS, 404 for foreign
resources, no content in logs, plain-text rendering, AI faithfulness); integration tests for
cross-user access on each new endpoint; dependency review; the CI checks (gitleaks, pip-audit,
pnpm audit, ZAP baseline + API scan, containers non-root/read-only, axe).

## Findings

| ID | Severity | Finding | Fix |
| --- | --- | --- | --- |
| SA3-01 | Low | **Race:** an overview / key points / open questions edit made while a regenerate was running could be lost silently (the worker carries edited sections over from the analysis it read first). | `PATCH /meetings/{id}/analysis` is refused with E-GEN-04 unless the meeting is completed (test `test_no_note_edits_while_regenerating`). |
| SA3-02 | Low | Full-text search (`content=true`) is the heaviest read query and had no per-user limit. | Separate limit, 600 searches per user per hour (searches are debounced 300 ms in the UI); over it, E-GEN-05. |

No high or medium findings.

## Verified controls (new since v2)

| Area | Check |
| --- | --- |
| Ownership | Every new endpoint (`PATCH /meetings/{id}`, `/analysis`, `/transcript`, `/regenerate`, decision create/delete, `export?format=pdf\|chat`, content search) runs in the user's RLS session and returns 404 for another user's meeting; each has a cross-user integration test. |
| Direct uploads (DD-02) | Signed upload URLs are single use, 2 h, scoped to `{user_id}/{meeting_id}/…`; the nginx route allows only PUT and logs nothing (the token is in the URL); finalize re-validates type, size, magic bytes and duration and deletes the object on failure; stale drafts are purged. |
| PDF (EXP-01) | All AI and user text is XML-escaped before ReportLab's Paragraph markup parser sees it (no tags, links, images or `<font>` attributes; the CVE-2023-33733 class of `rl_safe_eval` issues is not reachable from content and is fixed in the pinned 5.1); no link annotations are produced (test). |
| Chat export (EXP-03) | Formatting characters inside content are replaced, so a quote cannot switch on bold/italic/code; text is flattened to one line per item. |
| Search (HIS-03) | Parameterised; `websearch_to_tsquery` accepts any input safely (tests with quotes, operators, SQL-like strings); snippets are plain text with ⟦ ⟧ markers, rendered by splitting, never as HTML. |
| Prompts (AI-08) | The combine step keeps the per-part notes (AI output derived from the transcript) inside `<partial_notes>` in the user message; the delimiter cannot be closed from content (test); system prompts contain no user text. Prompt versions bumped (`analysis-v1.2`, `combine-v1.0`). |
| Faithfulness | Merged long-meeting items go through the same evidence / owner / date checks against the full transcript; transcript edits re-check evidence of unconfirmed AI items and flag them (BR-11). |
| Retention (PRV-01) | Runs as the service role from a specific query; paths re-checked with `owned_path`; a storage failure leaves rows unchanged; "keep" is never purged. |
| Logs | New code logs IDs, counts and error codes only (chunks count, retention counts); no transcript, notes or names. |
| Accessibility tooling | axe-core runs only in tests; the browser check uses `bypassCSP` in its own test context only (the app's Trusted Types CSP correctly blocks script injection). |
| Dependencies | New: reportlab 5.1 (BSD) + pillow 13 (HPND), axe-core 4.14 (MPL-2.0, dev only). pip-audit and pnpm audit clean in CI. Dependabot ignores unsupported lines (Python 3.13+, Node 25+, nginx mainline) and TypeScript 7 until typescript-eslint supports it. |
| Cloud configuration | `docs/security/cloud-deploy-checklist.md` (sections 1–6) and `scripts/check_deploy.py` hosted mode; to be run by the owner after provisioning (#25). |

## Residual risks

| ID | Risk | Plan |
| --- | --- | --- |
| RR3-1 | The hosted environment is not provisioned yet, so the cloud checks have not run against real Supabase/Render/Vercel. | Owner provisions (#25); run the checklist and `check_deploy.py`. |
| RR3-2 | The PDF uses the standard Helvetica font: characters outside Latin-1 (e.g. Devanagari names) may not render. Not a security issue; noted for the pilot. | Bundle a Unicode font (e.g. Noto Sans, OFL) if pilot users need it. |
| RR3-3 | The full-text search uses English stemming; names and non-English words match only exactly. | Revisit with semantic search (M6). |
