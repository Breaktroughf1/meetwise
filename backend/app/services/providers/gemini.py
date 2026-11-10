"""Gemini 2.5 Flash (paid tier) with JSON-schema output (ADR-005, docs/08 §5)."""

import asyncio
from decimal import Decimal

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.services.providers.base import LLMResult, ProviderError

# USD per 1M tokens, paid tier (check https://ai.google.dev/pricing when changing models).
PRICING: dict[str, tuple[Decimal, Decimal]] = {
    "gemini-2.5-flash": (Decimal("0.30"), Decimal("2.50")),
}
RETRYABLE = {408, 429, 500, 502, 503, 504}


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> Decimal | None:
    price = PRICING.get(model)
    if price is None:
        return None
    cost = (price[0] * input_tokens + price[1] * output_tokens) / Decimal(1_000_000)
    return cost.quantize(Decimal("0.00001"))


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        retries: int = 3,
        backoff_s: float = 2.0,
        client: genai.Client | None = None,
    ):
        self.model = model
        self._client = client or genai.Client(api_key=api_key)
        self._retries = retries
        self._backoff = backoff_s

    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            temperature=0.2,
        )
        for attempt in range(self._retries):
            try:
                res = await self._client.aio.models.generate_content(
                    model=self.model, contents=user, config=config
                )
                usage = res.usage_metadata
                return LLMResult(
                    text=res.text or "",
                    model=self.model,
                    input_tokens=usage.prompt_token_count if usage else None,
                    output_tokens=(
                        (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                        if usage
                        else None
                    ),
                )
            except genai_errors.APIError as exc:
                if exc.code not in RETRYABLE:
                    raise ProviderError("E-AI-01", f"gemini rejected request: {exc.code}") from exc
            except (TimeoutError, OSError):
                pass
            if attempt < self._retries - 1:
                await asyncio.sleep(self._backoff * 2**attempt)
        raise ProviderError("E-AI-02", "gemini unavailable after retries")
