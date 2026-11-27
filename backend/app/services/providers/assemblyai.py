"""AssemblyAI batch transcription with speaker labels (ADR-004).

Demo: audio bytes are uploaded to AssemblyAI's upload endpoint (works for local storage too);
after the demo, ADR-003 switches to signed storage URLs. Transcripts are deleted at the provider
once fetched (docs/15 §1).
"""

import asyncio

import httpx

from app.services.providers.base import ProviderError, TranscriptionResult, Utterance

API = "https://api.assemblyai.com/v2"


class AssemblyAIProvider:
    name = "assemblyai"

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        retries: int = 3,
        backoff_s: float = 1.0,
    ) -> None:
        self._headers = {"authorization": api_key}
        self._transport = transport
        self._retries = retries
        self._backoff = backoff_s

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            headers=self._headers, timeout=httpx.Timeout(120, connect=10), transport=self._transport
        )

    async def _request(self, method: str, url: str, **kw: object) -> httpx.Response:
        """Retry network errors and 5xx/429 with exponential backoff; then E-STT-01."""
        last = ""
        for attempt in range(self._retries):
            try:
                async with self._client() as client:
                    res = await client.request(method, url, **kw)  # type: ignore[arg-type]
                if res.status_code < 500 and res.status_code != 429:
                    return res
                last = f"HTTP {res.status_code}"
            except httpx.HTTPError as exc:
                last = type(exc).__name__
            if attempt < self._retries - 1:
                await asyncio.sleep(self._backoff * 2**attempt)
        raise ProviderError("E-STT-01", f"assemblyai unavailable: {last}")

    async def submit(self, audio: bytes, *, word_hints: list[str] | None = None) -> str:
        up = await self._request("POST", f"{API}/upload", content=audio)
        if up.status_code >= 300:
            raise ProviderError("E-STT-01", f"upload rejected: HTTP {up.status_code}")
        body: dict[str, object] = {"audio_url": up.json()["upload_url"], "speaker_labels": True}
        if word_hints:  # STT-05: names and terms, already bounded by services/stt_hints.py
            body["word_boost"] = list(word_hints)
            body["boost_param"] = "default"
        job = await self._request("POST", f"{API}/transcript", json=body)
        if job.status_code >= 300:
            raise ProviderError("E-STT-01", f"submit rejected: HTTP {job.status_code}")
        return str(job.json()["id"])

    async def poll(self, job_id: str) -> TranscriptionResult | None:
        res = await self._request("GET", f"{API}/transcript/{job_id}")
        if res.status_code >= 300:
            raise ProviderError("E-STT-01", f"poll rejected: HTTP {res.status_code}")
        body = res.json()
        status = body.get("status")
        if status == "error":
            raise ProviderError("E-STT-01", "provider reported a transcription error")
        if status != "completed":
            return None
        utterances = [
            Utterance(
                start_ms=u.get("start"),
                end_ms=u.get("end"),
                speaker=f"Speaker {u['speaker']}" if u.get("speaker") else None,
                text=str(u.get("text", "")).strip(),
            )
            for u in body.get("utterances") or []
            if str(u.get("text", "")).strip()
        ]
        duration = body.get("audio_duration")
        result = TranscriptionResult(utterances, round(duration) if duration else None)
        try:  # best effort: don't keep the transcript at the provider
            await self._request("DELETE", f"{API}/transcript/{job_id}")
        except ProviderError:
            pass
        return result
