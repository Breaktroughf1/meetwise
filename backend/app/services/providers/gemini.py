"""Gemini 2.5 Flash (paid tier) with JSON-schema output (ADR-005, docs/08 §5)."""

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
PRICING: dict[str, tuple[Decimal, Decimal]] = {
    "gemini-2.5-flash": (Decimal("0.30"), Decimal("2.50")),
}
RETRYABLE = {408, 429, 500, 502, 503, 504}
log = logging.getLogger("meetwise.providers.gemini")
_LONG_QUOTED = re.compile(r"(['\"])[^'\"]{40,}\1")


def safe_api_error(exc: genai_errors.APIError) -> str:
    """Status and a short message for logs. Google's messages describe the request structure
    (field paths, key problems); long quoted strings are dropped in case one echoes content."""
    message = _LONG_QUOTED.sub("<redacted>", str(getattr(exc, "message", "") or ""))
    return f"{exc.code} {getattr(exc, 'status', '') or ''}: {message}"[:300]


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


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        retries: int = 3,
        backoff_s: float = 2.0,
        request_timeout_s: float = 90.0,
        client: genai.Client | None = None,
    ):
        self.model = model
        self.request_timeout_s = request_timeout_s
        self._client = client or genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(request_timeout_s * 1000)),  # ms
        )
        self._retries = retries
        self._backoff = backoff_s

    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult:
        config = types.GenerateContentConfig(**request_config(system, schema))
        for attempt in range(self._retries):
            log.info(
                "gemini request",
                extra={
                    "provider": self.name,
                    "model": self.model,
                    "attempt": attempt + 1,
                    "duration_ms": int(self.request_timeout_s * 1000),  # the request's time limit
                },
            )
            try:
                res = await self._client.aio.models.generate_content(
                    model=self.model, contents=user, config=config
                )
                usage = res.usage_metadata
                text = res.text or ""
                reason = finish_reason(res)
                log.info(
                    "gemini response",
                    extra={
                        "provider": self.name,
                        "model": self.model,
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
                    model=self.model,
                    input_tokens=usage.prompt_token_count if usage else None,
                    output_tokens=(
                        (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                        if usage
                        else None
                    ),
                )
            except genai_errors.APIError as exc:
                detail = safe_api_error(exc)
                log.warning(
                    "gemini api error",
                    extra={
                        "provider": self.name,
                        "model": self.model,
                        "attempt": attempt + 1,
                        "status_code": exc.code,
                        "error_detail": detail,
                    },
                )
                if exc.code not in RETRYABLE:
                    raise ProviderError("E-AI-01", f"gemini rejected request: {detail}") from exc
            except (TypeError, AttributeError, KeyError, ValueError):
                raise  # programming errors: never retried or hidden
            except Exception as exc:  # timeouts and connection errors (the SDK's HTTP client
                # raises its own exception types, not OSError/TimeoutError)
                log.warning(
                    "gemini network error",
                    extra={
                        "provider": self.name,
                        "attempt": attempt + 1,
                        "error_type": type(exc).__name__,
                    },
                )
            if attempt < self._retries - 1:
                await asyncio.sleep(self._backoff * 2**attempt)
        raise ProviderError("E-AI-02", "gemini unavailable after retries")
