"""Gemini (paid tier) with JSON-schema output and a fallback model (ADR-005, AI-01, docs/08 §5)."""

import asyncio
import logging
import re
from decimal import Decimal

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.services.providers.base import LLMResult, ProviderError
from app.services.providers.gemini_schema import to_gemini_schema

# USD per 1M tokens, paid tier (check https://ai.google.dev/pricing when changing models).
# gemini-3.5-flash / 3.1-flash-lite: price not yet confirmed by the owner, so cost stays null.
PRICING: dict[str, tuple[Decimal, Decimal]] = {
    "gemini-2.5-flash": (Decimal("0.30"), Decimal("2.50")),
}
RETRYABLE = {408, 429, 500, 502, 503, 504}
log = logging.getLogger("meetwise.providers.gemini")
_LONG_QUOTED = re.compile(r"(['\"])[^'\"]{40,}\1")


_QUOTA_METRIC = re.compile(r"Quota exceeded for metric:\s*([\w./-]+)")


def quota_metrics(exc: genai_errors.APIError) -> list[str]:
    """Names of the quotas Google says were exceeded (e.g. ..._free_tier_requests)."""
    return _QUOTA_METRIC.findall(str(getattr(exc, "message", "") or ""))


def is_free_tier(exc: genai_errors.APIError) -> bool:
    return exc.code == 429 and any("free_tier" in m for m in quota_metrics(exc))


def safe_api_error(exc: genai_errors.APIError) -> str:
    """Status and a short message for logs. Google's messages describe the request structure
    (field paths, key problems); long quoted strings are dropped in case one echoes content.
    Exceeded quota names come first so truncation never hides them."""
    message = _LONG_QUOTED.sub("<redacted>", str(getattr(exc, "message", "") or ""))
    metrics = quota_metrics(exc)
    prefix = f"[quota: {', '.join(sorted(set(metrics)))}] " if metrics else ""
    return f"{exc.code} {getattr(exc, 'status', '') or ''}: {prefix}{message}"[:400]


class FreeTierRejected(ProviderError):
    """GEMINI_TIER=paid, but Google reported free-tier quota for this key: the app would be telling
    users their content is not used for training when it may be. Never retried, no fallback
    (same key). With GEMINI_TIER=free (AI-03) a free-tier 429 is ordinary quota exhaustion."""


def finish_reason(res: object) -> str | None:
    candidates = getattr(res, "candidates", None) or []
    reason = getattr(candidates[0], "finish_reason", None) if candidates else None
    if reason is None:
        feedback = getattr(res, "prompt_feedback", None)
        blocked = getattr(feedback, "block_reason", None) if feedback else None
        return f"PROMPT_BLOCKED:{getattr(blocked, 'name', blocked)}" if blocked else None
    return str(getattr(reason, "name", reason))


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> Decimal | None:
    price = PRICING.get(model)
    if price is None:
        return None
    cost = (price[0] * input_tokens + price[1] * output_tokens) / Decimal(1_000_000)
    return cost.quantize(Decimal("0.00001"))


TEMPERATURE = 0.2


def request_config(system: str, schema: type[BaseModel]) -> dict[str, object]:
    """The generation settings the app sends (also replayed step by step by check-ai --probe)."""
    return {
        "system_instruction": system,
        "response_mime_type": "application/json",
        # Simplified copy for the model; the full Pydantic schema still validates the reply.
        "response_json_schema": to_gemini_schema(schema.model_json_schema()),
        "temperature": TEMPERATURE,
    }


NO_FALLBACK = {401, 403}  # the same key would fail on any model


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        fallback_model: str | None = None,
        tier: str = "paid",
        retries: int | None = None,
        backoff_s: float = 2.0,
        request_timeout_s: float = 60.0,
        client: genai.Client | None = None,
    ):
        self.model = model
        self.tier = tier
        # A second model for when the main one is overloaded or unavailable (owner request).
        self.fallback_model = fallback_model if fallback_model and fallback_model != model else None
        # 2 attempts per model with a fallback, so both fit in the 5-minute analysis limit.
        self._retries = retries if retries is not None else (2 if self.fallback_model else 3)
        self.request_timeout_s = request_timeout_s
        self._client = client or genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(request_timeout_s * 1000)),  # ms
        )
        self._backoff = backoff_s

    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult:
        config = types.GenerateContentConfig(**request_config(system, schema))
        try:
            return await self._generate(self.model, user, config)
        except ProviderError as exc:
            if (
                self.fallback_model is None
                or exc.http_status in NO_FALLBACK
                or isinstance(exc, FreeTierRejected)
            ):
                raise
            log.warning(
                "gemini fallback",
                extra={
                    "provider": self.name,
                    "model": self.fallback_model,
                    "error_detail": f"{self.model} failed with {exc.code}"
                    + (f" (HTTP {exc.http_status})" if exc.http_status else ""),
                },
            )
            return await self._generate(self.fallback_model, user, config)

    async def _generate(
        self, model: str, user: str, config: types.GenerateContentConfig
    ) -> LLMResult:
        last_status: int | None = None
        for attempt in range(self._retries):
            log.info(
                "gemini request",
                extra={
                    "provider": self.name,
                    "model": model,
                    "attempt": attempt + 1,
                    "duration_ms": int(self.request_timeout_s * 1000),  # the request's time limit
                },
            )
            try:
                res = await self._client.aio.models.generate_content(
                    model=model, contents=user, config=config
                )
                usage = res.usage_metadata
                text = res.text or ""
                reason = finish_reason(res)
                log.info(
                    "gemini response",
                    extra={
                        "provider": self.name,
                        "model": model,
                        "attempt": attempt + 1,
                        "finish_reason": reason,
                        "output_chars": len(text),
                        "input_tokens": usage.prompt_token_count if usage else None,
                        "output_tokens": usage.candidates_token_count if usage else None,
                        "error_detail": (
                            f"thoughts_tokens={usage.thoughts_token_count}" if usage else None
                        ),
                    },
                )
                return LLMResult(
                    text=text,
                    finish_reason=reason,
                    model=model,  # the model that actually answered (main or fallback)
                    input_tokens=usage.prompt_token_count if usage else None,
                    output_tokens=(
                        (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                        if usage
                        else None
                    ),
                )
            except genai_errors.APIError as exc:
                detail = safe_api_error(exc)
                last_status = exc.code
                log.warning(
                    "gemini api error",
                    extra={
                        "provider": self.name,
                        "model": model,
                        "attempt": attempt + 1,
                        "status_code": exc.code,
                        "error_detail": detail,
                    },
                )
                if is_free_tier(exc) and self.tier == "free":
                    # Per-model daily/minute quota used up: retrying this model now is pointless,
                    # the fallback model has its own quota (AI-03).
                    raise ProviderError(
                        "E-AI-02", f"free-tier quota exhausted for {model}", http_status=429
                    ) from exc
                if is_free_tier(exc):
                    log.error(
                        "gemini free tier",
                        extra={"provider": self.name, "model": model, "error_detail": detail},
                    )
                    raise FreeTierRejected(
                        "E-AI-01",
                        "GEMINI_TIER=paid but the key is on the free tier: enable billing for its"
                        " project, or set GEMINI_TIER=free (the app then tells users)",
                        http_status=429,
                    ) from exc
                if exc.code not in RETRYABLE:
                    raise ProviderError(
                        "E-AI-01", f"gemini rejected request: {detail}", http_status=exc.code
                    ) from exc
            except (TypeError, AttributeError, KeyError, ValueError):
                raise  # programming errors: never retried or hidden
            except Exception as exc:  # timeouts and connection errors (the SDK's HTTP client
                # raises its own exception types, not OSError/TimeoutError)
                log.warning(
                    "gemini network error",
                    extra={
                        "provider": self.name,
                        "model": model,
                        "attempt": attempt + 1,
                        "error_type": type(exc).__name__,
                    },
                )
            if attempt < self._retries - 1:
                await asyncio.sleep(self._backoff * 2**attempt)
        raise ProviderError("E-AI-02", "gemini unavailable after retries", http_status=last_status)
