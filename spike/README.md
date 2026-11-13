# Provider smoke test (demo task D-05)

`smoke.py` proves the API keys and the analysis prompt work before any app code depends on them:

1. Transcript path: `uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt --date 2026-11-14`
   → sends the text to Gemini (`LLM_MODEL`, default gemini-3.5-flash) with `backend/app/prompts/analysis-v1.1.md` and the `MeetingAnalysis` schema (docs/08 §5.1); prints JSON, latency and tokens.
2. Audio path: `uv run smoke.py ../fixtures/audio/demo-sprint-planning.m4a --date 2026-11-14`
   → AssemblyAI (speaker labels on) → transcript → Gemini as above.

Keys come from `spike/.env` (copy `.env.example`; git-ignored). Compare the output with the expected notes at the bottom of the demo transcript.

3. Offline check (no keys, no API calls): `uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt --dry-run`

The script refuses to call Gemini unless `GEMINI_TIER=paid`, and deletes the AssemblyAI transcript after reading it.
