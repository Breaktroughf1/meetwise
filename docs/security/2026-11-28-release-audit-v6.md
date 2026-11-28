# Release audit v6 (2026-11-28): v1.2.0

Scope: everything on `develop` since v1.1.0 (`6fe5409`). That covers GPU speaker detection, the
`fetch-models` command, the telemetry and warning changes, the build-download hardening, and the
two-step verification browser test. It also re-checks every item of the 16 open GitHub issues
against the code. Method:
- code review of the changes;
- the full backend, frontend and browser test suites on a stack rebuilt from `develop`;
- dependency and secret scans.

## Findings and fixes

| # | Severity | Finding | Fix |
| --- | --- | --- | --- |
| 1 | Low | The two-step verification browser test had not been updated for the name field at sign-up (S-01), and its sign-in labels were ambiguous. CI did not run it, so it failed unnoticed. | The test is fixed (7 of 7 steps pass), and CI now runs it and `auth-flows`. |
| 2 | Low | Two lint errors (B028) went in with the warning-filter test. | Fixed; `ruff check` is clean. |
| 3 | Low | One Docker build attempt failed on a timed-out 1 GB PyTorch download, and a retry downloaded everything again. | BuildKit cache mount for uv, longer timeouts and 10 retries. |
| 4 | Info | The GPU speaker-detection image uses CUDA 12.6 libraries on CUDA 12.4 (r550) drivers. | This relies on CUDA minor-version compatibility, and it was verified on the owner's GPU (`up` reports that speaker detection runs on the GPU). Without the GPU, speaker detection falls back to the CPU when the GPU fails to start or runs out of memory (tested); `DIARIZATION_DEVICE=cpu` switches it off. |

Checked with no finding:
- **Speaker detection logs:** they hold only the device, the model name and the speaker count, never
  audio or transcript text. Error details are the first line of the library error, capped at 300
  characters.
- **Model downloads:** they need `HF_TOKEN` only once (`fetch-models`). The worker never contacts
  the Hub when `AIRGAPPED=true`, and pyannote and onnxruntime telemetry are switched off.
- **New settings:** `DIARIZATION_DEVICE` is validated (`auto|cpu|cuda`) and documented in
  `backend/.env.example`.

## Scans

- `pip-audit`:
  - runtime, `gpu`, `diarization` and `diarization-gpu` package sets: no known vulnerabilities;
  - PyTorch is audited by its upstream versions (torch 2.14.1 and 2.15.0, torchaudio 2.11.0 and
    2.11.1), because the CPU and CUDA builds come from download.pytorch.org.
- `pnpm audit --prod`: no known vulnerabilities.
- `gitleaks` over the full history (185 commits): no leaks.
- `./meetwise verify`: 16 of 16 checks pass.

## Tests

- **Backend:** 522 passed (1 skipped) with 95% coverage. CI's floor is 85%.
- **Frontend:** 142 passed; lint, typecheck and build are clean.
- **Browser:** all pass with 0 axe violations and no console or CSP errors:
  - `full-flow`
  - `auth-flows`
  - `mfa-flow` (7 steps)
  - `test-kit`
  - `a11y`

## Open issues review

All engineering items in the 16 open issues (milestones M1–M8 and audit follow-ups R-1..R-9 and
RR-1..RR-7) are built and tested on `develop`. The remaining items are owner tasks, tracked in
one owner checklist issue:
- cloud accounts and secrets;
- live runs with paid provider keys;
- Gemini prices for cost logging;
- grievance contact and `HEALTH_URL`;
- interviews and usability sessions;
- the other 11 gold meetings;
- pilot users, metrics and go/no-go;
- milestone tags.

## Accepted risks

- **GitHub Actions:** CI runs have failed before any job starts since 2026-11-27. That is an account
  or billing state, not a code failure, and this release was verified with the full local run above.
  Check Settings, Billing, Actions.
- **Gold set:** it has 1 of 12 meetings, so evaluation numbers are a harness check, not proof of
  quality, until the owner annotates the rest.
- **Earlier accepted risks still apply** (audit v5): media served by reading the whole file, name
  matching for Assigned to me, and the display-name length set through the API.
