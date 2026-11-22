"""Diagnose the AI analysis step with the providers configured in backend/.env.

    ./meetwise check-ai              # or: docker compose exec api python -m scripts.check_ai
    ./meetwise check-ai --show-output
    ./meetwise check-ai --list-models          # models this key may use for generateContent
    ./meetwise check-ai --model gemini-x-flash # try another model without editing backend/.env
    ./meetwise check-ai --probe [--model M]    # which request setting does this model reject?

Runs the exact production pipeline (prompt, schema, validation, repair retry) on the bundled sample
transcript (backend/app/samples/sprint-planning.txt: sample text, not user data) and prints what
went wrong: provider API errors, finish reason (e.g. MAX_TOKENS, SAFETY), token counts and the
schema paths that failed validation. --show-output also prints the model's raw reply for the
sample transcript to this terminal (nothing is written to logs or stored).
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
from app.services.providers.fake import SAMPLE_TRANSCRIPT
from app.services.transcript_text import parse_transcript_text

TITLE = "Sprint planning"
PARTICIPANTS = ["Priya", "Ravi", "Anita"]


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


TINY_SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}


def probe_steps(system: str) -> list[tuple[str, dict[str, object]]]:
    """Cumulative steps: each adds one production setting; the last one is exactly what the app
    sends (request_config). The prompt is a fixed 'reply ok' line, never meeting content."""
    from app.schemas.analysis import MeetingAnalysis
    from app.services.providers.gemini import TEMPERATURE, request_config

    full = request_config(system, MeetingAnalysis)
    return [
        ("plain text request", {}),
        ("+ system instruction", {"system_instruction": system}),
        ("+ JSON output", {"system_instruction": system, "response_mime_type": "application/json"}),
        (
            "+ small JSON schema",
            {
                "system_instruction": system,
                "response_mime_type": "application/json",
                "response_json_schema": TINY_SCHEMA,
            },
        ),
        ("+ MeetWise schema", {k: v for k, v in full.items() if k != "temperature"}),
        (f"+ temperature {TEMPERATURE} (= the app's request)", full),
    ]


def schema_variants() -> list[tuple[str, dict[str, object]]]:
    """Schemas that each differ in one feature, to name what a model rejects."""
    from app.schemas.analysis import MeetingAnalysis
    from app.services.providers.gemini_schema import to_gemini_schema

    full = MeetingAnalysis.model_json_schema()
    sent = to_gemini_schema(full)
    with_limits = to_gemini_schema(full)

    def add_limits(app_node: object, full_node: object) -> None:  # put maxLength back
        if isinstance(app_node, dict) and isinstance(full_node, dict):
            if "maxLength" in full_node:
                app_node["maxLength"] = full_node["maxLength"]
            for key, sub in app_node.items():
                ref = full_node.get(key)
                if key == "items" and isinstance(ref, dict) and "$ref" in ref:
                    ref = full["$defs"][ref["$ref"].rsplit("/", 1)[-1]]
                add_limits(sub, ref)

    add_limits(with_limits, full)
    return [
        ("full Pydantic schema ($defs/$ref, anyOf, limits, format, titles)", full),
        ("simplified schema (what the app sends)", sent),
        ("simplified + maxLength limits", with_limits),
    ]


async def probe(model_override: str | None) -> int:
    from google import genai
    from google.genai import errors as genai_errors
    from google.genai import types

    from app.services.prompts import load_prompt
    from app.services.providers.gemini import safe_api_error

    settings = get_settings()
    model = model_override or settings.llm_model
    key = settings.gemini_api_key.get_secret_value()
    if not key:
        print("FAIL  GEMINI_API_KEY is empty in backend/.env")
        return 1
    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(timeout=int(settings.llm_request_timeout_s * 1000)),
    )
    system = load_prompt().system
    print(f"Probing {model} (prompt: 'Reply with ok', no meeting content):")
    for label, config in probe_steps(system):
        try:
            res = await client.aio.models.generate_content(
                model=model,
                contents='Reply with ok (as {"ok": true} if JSON is requested).',
                config=types.GenerateContentConfig(**config),  # type: ignore[arg-type]
            )
            print(f"  OK    {label}  ({len(res.text or '')} chars)")
        except genai_errors.APIError as exc:
            print(f"  FAIL  {label}: {safe_api_error(exc)}")
            if exc.code == 400:
                print(f"=> {model} rejects the setting added in '{label}'.")
                if "schema" in label.lower():
                    await probe_schemas(client, model, system)
                return 1
            if exc.code in (429, 503, 504):
                print("=> the model is overloaded right now; try again later.")
                return 1
            print(f"=> {model} cannot be used with this key (HTTP {exc.code}).")
            return 1  # 401/403/404 etc.: later steps would fail the same way
        except Exception as exc:  # network/TLS errors from the SDK's HTTP client
            print(f"  FAIL  {label}: could not reach Gemini ({type(exc).__name__})")
            return 1
    print(f"=> {model} accepts the app's request settings.")
    return 0


async def probe_schemas(client, model: str, system: str) -> None:  # type: ignore[no-untyped-def]
    from google.genai import errors as genai_errors
    from google.genai import types

    from app.services.providers.gemini import safe_api_error

    print("Schema variants:")
    for label, schema in schema_variants():
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema,
        )
        try:
            await client.aio.models.generate_content(
                model=model, contents="Reply with ok.", config=config
            )
            print(f"  OK    {label}")
        except genai_errors.APIError as exc:
            print(f"  FAIL  {label}: {safe_api_error(exc)}")
        except Exception as exc:
            print(f"  FAIL  {label}: could not reach Gemini ({type(exc).__name__})")


async def check(show_output: bool, meeting_date: date, model_override: str | None = None) -> int:
    configure_logging()  # JSON diagnostics (metadata only) on stderr
    settings = get_settings()
    if model_override:  # test exactly this model: no fallback for this run
        settings = settings.model_copy(
            update={
                "llm_model": model_override,
                "ollama_model": model_override,
                "llm_fallback_model": "",
            }
        )
    if settings.llm_provider == "ollama":
        print(
            f"LLM provider: ollama  model: {settings.ollama_model}  "
            f"base_url: {settings.ollama_base_url}  airgapped: {settings.airgapped}"
        )
    else:
        provider, model, tier = settings.llm_provider, settings.llm_model, settings.gemini_tier
        fallback = settings.llm_fallback_model or "off"
        print(f"LLM provider: {provider}  model: {model}  fallback: {fallback}  tier: {tier}")
    if settings.llm_provider == "gemini" and not settings.gemini_api_key.get_secret_value():
        print("FAIL  GEMINI_API_KEY is empty in backend/.env (run ./meetwise up after setting it)")
        return 1
    spoken = [s for s in parse_transcript_text(SAMPLE_TRANSCRIPT.read_text()) if s.speaker]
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
        print(f"  reply {i}: model={r.model} finish_reason={reason} chars={size} tokens_out={out}")
        if show_output:
            print(f"----- raw reply {i} (demo script only) -----\n{r.text}\n-----")
    return code


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--show-output", action="store_true")
    ap.add_argument("--date", type=date.fromisoformat, default=date(2026, 11, 14))
    ap.add_argument("--model", help="try this model instead of LLM_MODEL (this run only)")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--probe", action="store_true", help="find the request setting a model rejects")
    args = ap.parse_args()
    if args.list_models:
        sys.exit(list_models())
    if args.probe:
        configure_logging()
        sys.exit(asyncio.run(probe(args.model)))
    sys.exit(asyncio.run(check(args.show_output, args.date, args.model)))


if __name__ == "__main__":
    main()
