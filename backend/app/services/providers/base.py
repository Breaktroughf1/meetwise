"""Provider interfaces (docs/08 §6). All speech-to-text and LLM calls go through these."""

from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel


class ProviderError(Exception):
    """A provider call failed. `code` is an FSD error code; message must not contain content."""

    def __init__(self, code: str, message: str = "", http_status: int | None = None) -> None:
        super().__init__(message or code)
        self.code = code
        self.http_status = http_status  # provider HTTP status, when there was one


@dataclass(frozen=True)
class Utterance:
    start_ms: int | None
    end_ms: int | None
    speaker: str | None
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    utterances: list[Utterance]
    duration_seconds: int | None

    @property
    def word_count(self) -> int:
        return sum(len(u.text.split()) for u in self.utterances)


class TranscriptionProvider(Protocol):
    name: str

    async def submit(self, audio: bytes, *, word_hints: list[str] | None = None) -> str:
        """Start a transcription job; returns the provider job id."""
        ...

    async def poll(self, job_id: str) -> TranscriptionResult | None:
        """None while still running; raises ProviderError on failure."""
        ...


@dataclass
class LLMResult:
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None  # e.g. STOP, MAX_TOKENS, SAFETY (diagnostics only)
    extra: dict[str, object] = field(default_factory=dict)


class LLMProvider(Protocol):
    name: str
    model: str

    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult:
        """Return raw JSON text for `schema`. Raises ProviderError (E-AI-02) on outage."""
        ...
