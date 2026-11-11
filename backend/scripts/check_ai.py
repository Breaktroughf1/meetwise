"""Diagnose the AI analysis step with the providers configured in backend/.env.

    ./meetwise check-ai              # or: docker compose exec api python -m scripts.check_ai
    ./meetwise check-ai --show-output
    ./meetwise check-ai --list-models          # models this key may use for generateContent
    ./meetwise check-ai --model gemini-x-flash # try another model without editing backend/.env

Runs the exact production pipeline (prompt, schema, validation, repair retry) on the bundled demo
script (fixtures/transcripts/demo-sprint-planning.txt: sample text, not user data) and prints what
went wrong: provider API errors, finish reason (e.g. MAX_TOKENS, SAFETY), token counts and the
schema paths that failed validation. --show-output also prints the model's raw reply for the
demo script to this terminal (nothing is written to logs or stored).
"""

import argparse
import asyncio
import sys
import time
from collections.abc import Iterable
from datetime import date

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.analysis_pipeline import AnalysisInvalid, run_analysis
from app.services.processing import LLM_TIMEOUT_S
from app.services.prompts import PromptSegment
from app.services.providers import get_llm_provider
from app.services.providers.base import LLMResult, ProviderError
from app.services.transcript_text import parse_transcript_text
from scripts.seed_demo import DEMO_TRANSCRIPT, PARTICIPANTS, TITLE


class Recorder:
    """Wraps the configured LLM provider and keeps each raw reply for --show-output."""

    def __init__(self, inner) -> None:  # type: ignore[no-untyped-def]
        self.inner = inner
        self.name = inner.name
        self.model = inner.model
        self.replies: list[LLMResult] = []

    async def generate_json(self, system, user, schema):  # type: ignore[no-untyped-def]
        result = await self.inner.generate_json(system, user, schema)
        self.replies.append(result)
        return result


def generate_models(models: Iterable[object]) -> list[str]:
    """Names of models that support generateContent (the call the app makes)."""
    names = []
    for m in models:
        actions = getattr(m, "supported_actions", None) or []
        if "generateContent" in actions:
            names.append(str(getattr(m, "name", "")).removeprefix("models/"))
    return sorted(names)


def list_models() -> int:
    from google import genai

    settings = get_settings()
    key = settings.gemini_api_key.get_secret_value()
    if not key:
        print("FAIL  GEMINI_API_KEY is empty in backend/.env")
        return 1
    from google.genai import errors as genai_errors

    from app.services.providers.gemini import safe_api_error

    client = genai.Client(api_key=key)  # keep a reference: the pager uses it lazily
    try:
        names = generate_models(client.models.list())
    except genai_errors.APIError as exc:
        print(f"FAIL  could not list models: {safe_api_error(exc)}")
        return 1
    except Exception as exc:  # network/TLS errors from the SDK's HTTP client (not OSError)
        print(f"FAIL  could not reach Gemini: {type(exc).__name__}")
        return 1
    print("Models this key can use for generateContent:")
    for name in names:
        print(f"  {name}" + ("   <- configured" if name == settings.llm_model else ""))
    return 0


async def check(show_output: bool, meeting_date: date, model_override: str | None = None) -> int:
    configure_logging()  # JSON diagnostics (metadata only) on stderr
    settings = get_settings()
    if model_override:
        settings = settings.model_copy(update={"llm_model": model_override})
    provider, model, tier = settings.llm_provider, settings.llm_model, settings.gemini_tier
    print(f"LLM provider: {provider}  model: {model}  tier: {tier}")
    if settings.llm_provider == "gemini" and not settings.gemini_api_key.get_secret_value():
        print("FAIL  GEMINI_API_KEY is empty in backend/.env (run ./meetwise up after setting it)")
        return 1
    spoken = [s for s in parse_transcript_text(DEMO_TRANSCRIPT.read_text()) if s.speaker]
    segments = [PromptSegment(i, i * 8000, s.speaker, s.text) for i, s in enumerate(spoken)]
    llm = Recorder(get_llm_provider(settings))
    print(
        f"Waiting for {settings.llm_provider} (each request up to"
        f" {settings.llm_request_timeout_s:.0f}s, whole check up to {LLM_TIMEOUT_S}s)…",
        flush=True,
    )
    started = time.monotonic()
    code = 0
    try:
        async with asyncio.timeout(LLM_TIMEOUT_S):  # same limit as the app (FSD §3)
            outcome = await run_analysis(
                llm,
                title=TITLE,
                meeting_date=meeting_date,
                participants=PARTICIPANTS,
                segments=segments,
            )
        review = sum(a.needs_review for a in outcome.action_items)
        print(
            f"PASS  notes generated in {time.monotonic() - started:.1f}s"
            f" with {outcome.llm_calls} call(s): "
            f"{len(outcome.decisions)} decisions, {len(outcome.action_items)} action items "
            f"({review} need review), {len(outcome.open_questions)} open questions; "
            f"tokens in/out {outcome.input_tokens}/{outcome.output_tokens}"
        )
    except ProviderError as exc:
        print(f"FAIL  provider error {exc.code}: {exc}")
        code = 1
    except AnalysisInvalid as exc:
        print(f"FAIL  output did not match the schema after the repair retry: {exc}")
        code = 1
    except TimeoutError:
        print(f"FAIL  no complete answer within {LLM_TIMEOUT_S}s (the app would show E-AI-02)")
        code = 1
    for i, r in enumerate(llm.replies, 1):
        reason, size, out = r.finish_reason, len(r.text), r.output_tokens
        print(f"  reply {i}: finish_reason={reason} chars={size} tokens_out={out}")
        if show_output:
            print(f"----- raw reply {i} (demo script only) -----\n{r.text}\n-----")
    return code


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--show-output", action="store_true")
    ap.add_argument("--date", type=date.fromisoformat, default=date(2026, 11, 14))
    ap.add_argument("--model", help="try this model instead of LLM_MODEL (this run only)")
    ap.add_argument("--list-models", action="store_true")
    args = ap.parse_args()
    if args.list_models:
        sys.exit(list_models())
    sys.exit(asyncio.run(check(args.show_output, args.date, args.model)))


if __name__ == "__main__":
    main()
