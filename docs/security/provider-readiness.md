# Provider readiness checklist (follow-up R-7)

The real AssemblyAI and Gemini paths are covered by contract tests with mocked transports
(`backend/tests/unit/test_assemblyai.py`, `backend/tests/unit/test_gemini_provider.py`) but have not
been run against the live APIs. Do this once with real keys before the demo, and record results here.

## 1. Smoke test (owner, ~5 minutes)

Use the built-in CLI diagnostics against the configured provider (local Ollama + Faster-Whisper, or cloud AssemblyAI + Gemini):

```bash
./meetwise check-ai --show-output
./meetwise check-stt path/to/recording.m4a --show-text
```

Pass criteria: valid JSON; "by Friday" left as words (the app resolves it from meeting date); slides task
has no owner; Firebase is not a decision; no task completed; owner never "MeetWise".

## 2. Record provider data handling (docs/15 §1)

Check each item in the provider's console or current terms; write the answer and the date checked.

| Item | AssemblyAI | Google Gemini API |
| --- | --- | --- |
| Billing on a paid plan (no free tier for real recordings) | | |
| Content used for training? (must be "no") | | |
| Retention of uploaded files / prompts | | |
| Deletion: app deletes the transcript via `DELETE /v2/transcript/{id}` after reading | done in code | n/a |
| Processing region | | |
| Spend limit / budget alert set | | |

## 3. Results

| Date | Who | Transcript path | Audio path | Latency | Tokens in/out | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |
