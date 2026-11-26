# Release audit v5 (2026-11-26): v1.0.0

Scope: everything on `develop` since audit v4. That covers the offline AI engine (faster-whisper, Ollama),
video and media playback, task exports, follow-up email, meeting templates (built-in and
user-managed), Tasks › Assigned to me, the name at sign-up, GPU transcription, the UI overhaul, and
the Dependabot updates. Method: code review of the new modules, the owner's test kit run end to end,
dependency and secrets scans, and the full CI suite.

## Findings and fixes

| # | Severity | Finding | Fix |
| --- | --- | --- | --- |
| 1 | Medium | User-written custom template instructions were appended to the **system** prompt, against CLAUDE.md rule 4. | They now go in the user message inside `<template_focus>`, with the tag defanged in the text and a quote-safe label. Built-in templates stay in the system prompt. |
| 2 | Medium | Meetings accepted any `template` string of any length on both upload paths. | Must be a built-in template or one of the user's own (E-GEN-03), max 64 characters. |
| 3 | Medium | Local transcription failed for every recording (E-STT-01): the package was missing, the model cache was read-only, and PyAV 19 broke the decoder. In-process jobs were lost on a worker restart. | Added the dependency and a writable `whisper-models` volume, pinned `av<19` (with a real-decode test), resubmit after restart, CPU fallback. |
| 4 | Low | Media Range: a suffix range (`bytes=-N`) returned the first N bytes. An unsatisfiable range sent the whole file. Every exception was swallowed. | `services/byte_range.py` with unit tests. Out-of-range requests return 416. |
| 5 | Low | Task export labelled AI confidence as `priority:`, did not mark unconfirmed or needs-review items, and the evidence was not a blockquote. | `confidence:`, `unconfirmed` and `needs-review` labels; a `> ` blockquote on every line. |
| 6 | Low | Media player's `aria-label` sat on a plain `div`, which screen readers ignore. | Now a labelled `<section>`. |
| 7 | Low | CI red since 2026-11-22. The gitleaks finding was a `test-…` placeholder. Lint drifted. The long-meeting tests fell under the chunk threshold. Coverage ignored async code. | Narrow gitleaks allowlist, lint fixed, tests sized from the threshold, coverage tracks greenlets (94.7%). |
| 8 | Low | The CI read-only check would not fail for a writable worker once it ran in a loop (SC2251). | Explicit `if … exit 1`. |
| 9 | Info | Endpoints without tests: media, task export, templates API, Templates page. | Integration and UI tests added. |

Checked with no finding:
- **Unauthenticated routes:** only `/health`, `/unsubscribe` (token) and `/shared/{token}`.
- **Unsafe code patterns:** no `dangerouslySetInnerHTML`, no SQL built from user input, no subprocess
  calls in the app.
- **Logging:** no transcript, email or note text in logs.
- **Container hardening:** the worker and API run as non-root with read-only filesystems, `cap_drop: ALL`
  and no-new-privileges.
- **Ollama bridge:** binds to Docker bridge addresses only, never to every interface.

## Scans

- `pip-audit` (runtime and GPU extras) and `pnpm audit`: no known vulnerabilities.
- `gitleaks` over the full history (172 commits): no leaks after the allowlist.
- `./meetwise verify`: 16 of 16 checks pass.
- axe: 0 violations on 13 screens, the Templates page included.

## Tests

- **Backend:** 493 passed with 94.7% coverage (CI floor 85).
- **Frontend:** 142 passed (coverage: statements 78, branches 72.7, functions 71, lines 80.3).
- **Browser:**
  - `e2e/full-flow.cjs`: 30 steps.
  - `e2e/auth-flows.cjs`: 8 steps.
  - `e2e/test-kit.cjs`: 13 steps (templates, video, bad files, exports, share, workspaces, Ask).
  - `e2e/a11y.cjs`.

  The full flow and the test-kit run now also run in CI.

## Accepted risks and follow-ups

- **Media scrubbing:** each media request reads the whole recording from storage (up to 50 MB) to serve
  a slice. That is fine at pilot scale; switch to ranged storage reads before larger files or many
  concurrent viewers.
- **Real-model quality:** CI and these tests use the fake STT and LLM. Real-model quality is checked on the
  GPU machine (`./meetwise check-stt`, `check-ai`). The test kit's silence file (E-STT-03) and its
  speaker separation need the real model. faster-whisper does not tell speakers apart.
- **Name matching for Assigned to me:** it can match two people with the same first name. It only
  filters and never writes an owner.
- **Display name length:** a display name set through the Supabase API directly, bypassing the form, has
  no length cap in the sign-up trigger.
- **Held-back dependency majors:** TypeScript 7 waits for typescript-eslint support, and Python 3.15 and
  Node 26 are held back by policy.
- **Spec gap:** the FSD has no screen spec for the Templates page, and the template-limit message reuses
  E-GEN-04. The owner should add an S-xx entry.
