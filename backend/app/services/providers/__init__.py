"""Provider selection by STT_PROVIDER / LLM_PROVIDER (docs/08 §6)."""

from app.core.config import Settings
from app.services.providers.base import LLMProvider, TranscriptionProvider


def get_stt_provider(settings: Settings) -> TranscriptionProvider:
    if settings.stt_provider == "assemblyai":
        from app.services.providers.assemblyai import AssemblyAIProvider

        return AssemblyAIProvider(settings.assemblyai_api_key.get_secret_value())
    from app.services.providers.fake import FakeTranscriptionProvider

    return FakeTranscriptionProvider()


def get_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "gemini":
        # AI-03: the free tier is allowed only when chosen explicitly (GEMINI_TIER=free); the UI
        # then tells users that Google may use the content (sample/consented recordings only).
        from app.services.providers.gemini import GeminiProvider

        return GeminiProvider(
            settings.gemini_api_key.get_secret_value(),
            settings.llm_model,
            fallback_model=settings.llm_fallback_model or None,
            tier=settings.gemini_tier,
            request_timeout_s=settings.llm_request_timeout_s,
        )
    from app.services.providers.fake import FakeLLMProvider

    return FakeLLMProvider()


def get_embedding_provider(settings: Settings):
    """SRCH-01: Gemini embeddings when the LLM is Gemini (same key and tier), else the fake."""
    from app.services.providers import embeddings

    if settings.llm_provider == "gemini":
        return embeddings.GeminiEmbeddingProvider(
            settings.gemini_api_key.get_secret_value(), settings.embedding_model
        )
    return embeddings.FakeEmbeddingProvider()
