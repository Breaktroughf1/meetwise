"""Ollama local LLM provider for 100% offline, air-gapped inference (Qwen 2.5 7B, Llama 3.1).

Connects to a local Ollama instance (default: http://localhost:11434) and uses Ollama's
native structured output format (JSON Schema). The grammar guarantees JSON, not every Pydantic
constraint, so the pipeline still validates and repairs. No egress as long as OLLAMA_BASE_URL is
local (enforced when AIRGAPPED=true, AUD-01).
"""

import logging
from typing import Any

import httpx
from pydantic import BaseModel

from app.services.chunking import OUTPUT_RESERVE_TOKENS
from app.services.providers.base import LLMResult, ProviderError

log = logging.getLogger("meetwise.providers.ollama")

DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen2.5:7b-instruct-q4_K_M"
TEMPERATURE = 0.2
NUM_CTX = 16384  # 16k context window for meeting transcripts


class OllamaProvider:
    name = "ollama"
    context_tokens = NUM_CTX  # read by the chunk planner (AUD-02)

    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_URL,
        model: str = DEFAULT_MODEL,
        *,
        request_timeout_s: float = 120.0,
        retries: int = 2,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.request_timeout_s = request_timeout_s
        self._retries = retries
        self._client = client

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is not None:
            return self._client
        return httpx.AsyncClient(timeout=httpx.Timeout(self.request_timeout_s, connect=10.0))

    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult:
        """Call Ollama /api/chat with format=<JSON schema> so the reply is valid JSON."""
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "format": schema.model_json_schema(),
            "options": {
                "temperature": TEMPERATURE,
                "num_ctx": NUM_CTX,
                # The reply stays inside the room the chunk planner keeps free (AUD-02), so it
                # never pushes the prompt out of the context window.
                "num_predict": OUTPUT_RESERVE_TOKENS,
            },
        }

        url = f"{self.base_url}/api/chat"
        close_client = False
        if self._client is not None:
            client = self._client
        else:
            client = httpx.AsyncClient(timeout=httpx.Timeout(self.request_timeout_s, connect=10.0))
            close_client = True

        last_error = ""

        try:
            for attempt in range(self._retries):
                try:
                    res = await client.post(url, json=payload)
                    if res.status_code == 200:
                        data = res.json()
                        content = data.get("message", {}).get("content", "").strip()
                        input_tokens = data.get("prompt_eval_count")
                        output_tokens = data.get("eval_count")
                        return LLMResult(
                            text=content,
                            model=self.model,
                            input_tokens=input_tokens,
                            output_tokens=output_tokens,
                            finish_reason="stop" if data.get("done") else None,
                            extra={"total_duration_ns": data.get("total_duration")},
                        )

                    last_error = f"HTTP {res.status_code}"
                    log.warning(
                        "ollama request failed",
                        extra={
                            "status": res.status_code,
                            "model": self.model,
                            "attempt": attempt + 1,
                        },
                    )
                except httpx.ConnectError as exc:
                    last_error = "ConnectError"
                    log.error(
                        "cannot connect to ollama",
                        extra={"base_url": self.base_url, "error": str(exc)},
                    )
                    raise ProviderError(
                        "E-AI-01",
                        f"Could not connect to Ollama at {self.base_url}."
                        " Ensure 'ollama serve' is running.",
                    ) from exc
                except httpx.TimeoutException:
                    last_error = "Timeout"
                    log.warning(
                        "ollama timeout",
                        extra={"timeout_s": self.request_timeout_s, "attempt": attempt + 1},
                    )
                except Exception as exc:
                    last_error = type(exc).__name__
                    log.warning(
                        "ollama exception", extra={"error_type": last_error, "attempt": attempt + 1}
                    )

            raise ProviderError(
                "E-AI-01",
                f"Ollama generation failed after {self._retries} attempts ({last_error}).",
            )
        finally:
            if close_client:
                await client.aclose()
