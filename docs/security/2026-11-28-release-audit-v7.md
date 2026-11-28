# Release audit v7 (2026-11-28): v1.3.0, open-source release

Scope: the open-source changes (AGPL-3.0 licence, notices, community files, source link) and
fixes for every risk still open from audits v5 and v6. Method:
- code review;
- the full backend, frontend and browser suites on a stack rebuilt from `develop`;
- a licence scan of every installed dependency;
- a secrets scan.

## Risks closed

| From | Risk | Fix |
| --- | --- | --- |
| v5 | Each media request read the whole recording (up to 50 MB) from storage to serve a slice. | Storage size via `HEAD` and the slice via an HTTP `Range` request. Open-ended ranges are capped at 2 MB, and whole-file responses are streamed. Checked against the real storage server (206, suffix ranges, 416). Tests make sure the endpoint never downloads a whole file. |
| v5 | A display name set through the Auth API directly had no length cap. | Migration `20261128000022`: the sign-up trigger trims and caps the name (80) and the notice version (32), and a blank name becomes null. CHECK constraints refuse longer values from any path. |
| v5 | "Assigned to me" could match two people who share a first name. | A first-name-only match does not count when another participant of that meeting has that first name. Full-name matches and links are unchanged; matching still never writes an owner. |
| v5 | The FSD had no Templates screen, and the UI-overhaul strings were not in the spec. | FSD S-14, a "Shared interface text" section, the S-05 *More actions* menu and the S-08 matching rule. These were applied at the owner's request. |
| v6 | Copyright holder undecided. | Breaktroughf1 and the contributors (`CONTRIBUTORS.md`). |
| v6 | The edit step in `full-flow` timed out once on CI. | Not reproduced in 4 local runs today. The step only continues after the save succeeds, and the failure report prints the page if it happens again. |
| v6 | The 20-job load test is opt-in and was skipped. | Run with `LOAD_TEST=1`: it passes. |
| Ops | `[W:onnxruntime] Failed to persist telemetry device ID` in worker logs. | Left in place on purpose and documented. A writable folder stops the message, but onnxruntime would then store a device ID and a telemetry database. The read-only filesystem keeps nothing, and telemetry events are off. |

## Open-source checks

- **Licence:** AGPL-3.0-only, using the official text from the SPDX licence list.
- **Dependency licences:** every installed Python and frontend package is MIT, BSD, Apache-2.0,
  ISC, PSF or MPL-2.0, and all are compatible. The six packages without licence metadata were
  checked by hand: pyannote is MIT, torchcodec is BSD-3. The AI models and Docker services are listed in
  `THIRD_PARTY_NOTICES.md`.
- **AGPL section 13:** "Source code (AGPL-3.0)" is shown on the sign-in pages, the public pages and
  Settings; forks set `VITE_SOURCE_URL`.
- **History:** gitleaks found no leaks. The only email addresses in the repository are test
  placeholders.

## Tests

- **Backend:** 529 passed, 0 skipped (load test included), 95% coverage; ruff clean.
- **Frontend:** 143 passed; lint and typecheck clean.
- **Browser:** all pass, with 0 axe violations and no console or CSP errors:
  - `full-flow`, 3 runs in a row, 30 steps each
  - `test-kit`, including "Play from" seeking through the ranged endpoint
  - `auth-flows`
  - `mfa-flow`
  - `a11y`
- **Stack checks:** `./meetwise verify` 16 of 16.

## Remaining (owner, not code)

- **GitHub Actions:** it has not run since 2026-11-27 (account or billing). A public repository
  gets free minutes.
- **Gold set:** 1 of 12 meetings is annotated.
- **Templates in the PRD:** templates have no PRD ID yet; the FSD marks S-14 as a post-M8 extension.
- **Dependency majors held back:** TypeScript 7 waits for typescript-eslint support, and Python 3.13+
  and Node 25+ are held back by policy. This is a deliberate hold, not a defect.
