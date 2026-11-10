# Provider readiness checklist (follow-up R-7)

The real AssemblyAI and Gemini paths are covered by contract tests with mocked transports
(`backend/tests/unit/test_assemblyai.py`, `backend/tests/unit/test_gemini_provider.py`) but have not
been run against the live APIs. Do this once with real keys before the demo, and record results here.

## 1. Smoke test (owner, ~10 minutes)

```bash
cp spike/.env.example spike/.env   # add ASSEMBLYAI_API_KEY and a PAID-tier GEMINI_API_KEY
cd spike && uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt --date 2026-11-14
cd spike && uv run smoke.py ../fixtures/audio/demo-sprint-planning.m4a --date 2026-11-14
```

Pass criteria: valid JSON; "by Friday" left as words (the app resolves it to 2026-11-20); slides task
has no owner; Firebase is not a decision; no task completed; owner never "MeetWise".
Then set `STT_PROVIDER=assemblyai`, `LLM_PROVIDER=gemini` in `backend/.env` and run the demo once.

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
