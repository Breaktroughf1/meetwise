"""Text embeddings for semantic search (SRCH-01/02, PLAN-01 Q4: Gemini embeddings).

Vectors have 768 dimensions and are L2-normalised, so cosine distance in pgvector works the same
for every provider. Errors raise ProviderError with content-free messages.
"""

import asyncio
import hashlib
import math
import re
from typing import Literal, Protocol

from app.services.providers.base import ProviderError

DIMENSIONS = 768
Task = Literal["document", "query"]


class EmbeddingProvider(Protocol):
    name: str
    model: str

    async def embed(self, texts: list[str], *, task: Task) -> list[list[float]]: ...


def normalise(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class FakeEmbeddingProvider:
    """Deterministic bag-of-words hashing (offline demos and tests): texts sharing words are
    close. Not semantic, but enough to exercise the whole search path."""

    name = "fake"
    model = "fake-embedding"

    async def embed(self, texts: list[str], *, task: Task) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * DIMENSIONS
            for word in re.findall(r"[a-z0-9']+", text.lower()):
                h = int.from_bytes(hashlib.sha256(word.encode()).digest()[:4], "big")
                vec[h % DIMENSIONS] += 1.0
            out.append(normalise(vec))
        return out


class GeminiEmbeddingProvider:
    """gemini-embedding-001 at 768 dimensions (re-normalised: only the full size is unit length)."""

    name = "gemini"
    BATCH = 100

    def __init__(self, api_key: str, model: str = "gemini-embedding-001", *, client=None) -> None:
        from google import genai

        self.model = model
        self._client = client or genai.Client(api_key=api_key)

    async def embed(self, texts: list[str], *, task: Task) -> list[list[float]]:
        from google.genai import types

        config = types.EmbedContentConfig(
            output_dimensionality=DIMENSIONS,
            task_type="RETRIEVAL_QUERY" if task == "query" else "RETRIEVAL_DOCUMENT",
        )
        out: list[list[float]] = []
        for i in range(0, len(texts), self.BATCH):
            batch = texts[i : i + self.BATCH]
            try:
                res = await asyncio.to_thread(
                    self._client.models.embed_content,
                    model=self.model,
                    contents=batch,
                    config=config,
                )
            except Exception as exc:  # SDK errors carry request details; keep only the type
                raise ProviderError("E-AI-02", f"embedding failed: {type(exc).__name__}") from exc
            vectors = [list(e.values or []) for e in (res.embeddings or [])]
            if len(vectors) != len(batch) or any(len(v) != DIMENSIONS for v in vectors):
                raise ProviderError("E-AI-01", "embedding response had the wrong shape")
            out.extend(normalise(v) for v in vectors)
        return out


class OllamaEmbeddingProvider:
    """Local nomic-embed-text via Ollama at 768 dimensions (100% offline)."""

    name = "ollama"
    BATCH = 32

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "nomic-embed-text",
        *,
        client=None,
    ) -> None:
        import httpx

        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client = client or httpx.AsyncClient(timeout=60.0)

    async def embed(self, texts: list[str], *, task: Task) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self.BATCH):
            batch = texts[i : i + self.BATCH]
            # nomic-embed-text supports search_document / search_query prefixes
            prefix = "search_query: " if task == "query" else "search_document: "
            inputs = [f"{prefix}{t}" for t in batch]

            try:
                res = await self._client.post(
                    f"{self.base_url}/api/embed",
                    json={"model": self.model, "input": inputs},
                )
                if res.status_code != 200:
                    raise ProviderError(
                        "E-AI-02", f"Ollama embedding failed with HTTP {res.status_code}"
                    )
                data = res.json()
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(
                    "E-AI-02", f"Ollama embedding connection error: {type(exc).__name__}"
                ) from exc

            vectors = data.get("embeddings") or []
            if len(vectors) != len(batch) or any(len(v) != DIMENSIONS for v in vectors):
                raise ProviderError(
                    "E-AI-01",
                    f"Ollama embedding returned unexpected shape (expected {DIMENSIONS} dims)",
                )
            out.extend(normalise(v) for v in vectors)
        return out
