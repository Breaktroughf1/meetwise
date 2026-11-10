"""Fake providers for tests and offline demos (no network). Selected with *_PROVIDER=fake."""

import json
import os
from pathlib import Path

from pydantic import BaseModel

from app.services.providers.base import LLMResult, TranscriptionResult, Utterance
from app.services.providers.fake_notes import demo_notes
from app.services.transcript_text import parse_transcript_text

FIXTURES = Path(os.environ.get("FIXTURES_DIR") or Path(__file__).resolve().parents[4] / "fixtures")
DEMO_TRANSCRIPT = FIXTURES / "transcripts" / "demo-sprint-planning.txt"


class FakeTranscriptionProvider:
    """Returns the demo role-play script as if it had been transcribed (8 s per line)."""

    name = "fake"

    def __init__(self, utterances: list[Utterance] | None = None) -> None:
        self._utterances = utterances

    async def submit(self, audio: bytes, *, word_hints: list[str] | None = None) -> str:
        return "fake-job"

    async def poll(self, job_id: str) -> TranscriptionResult | None:
        if self._utterances is None:
            segs = parse_transcript_text(DEMO_TRANSCRIPT.read_text(encoding="utf-8"))
            spoken = [s for s in segs if s.speaker]  # skip the script's header lines
            self._utterances = [
                Utterance(i * 8000, i * 8000 + 7500, s.speaker, s.text)
                for i, s in enumerate(spoken)
            ]
        end = self._utterances[-1].end_ms if self._utterances else 0
        return TranscriptionResult(list(self._utterances), (end or 0) // 1000)


class FakeLLMProvider:
    """Returns canned JSON responses in order (the last one repeats). Default: demo notes."""

    name = "fake"
    model = "fake-llm"

    def __init__(self, responses: list[str | dict[str, object]] | None = None) -> None:
        self._responses = responses
        self.calls: list[tuple[str, str]] = []

    async def generate_json(self, system: str, user: str, schema: type[BaseModel]) -> LLMResult:
        self.calls.append((system, user))
        if self._responses is None:
            self._responses = [demo_notes()]
        item = self._responses[min(len(self.calls), len(self._responses)) - 1]
        text = item if isinstance(item, str) else json.dumps(item)
        return LLMResult(
            text=text, model=self.model, input_tokens=len(user) // 4, output_tokens=len(text) // 4
        )
