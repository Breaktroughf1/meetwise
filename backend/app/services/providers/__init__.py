"""Provider selection by STT_PROVIDER / LLM_PROVIDER (docs/08 §6)."""

from app.core.config import Settings
from app.services.providers.base import LLMProvider, TranscriptionProvider


def get_stt_provider(settings: Settings) -> TranscriptionProvider:
    if settings.stt_provider == "assemblyai":
        from app.services.providers.assemblyai import AssemblyAIProvider

        return AssemblyAIProvider(settings.assemblyai_api_key.get_secret_value())
    if settings.stt_provider in ("faster-whisper", "whisper"):
        from app.services.providers.faster_whisper import FasterWhisperProvider

        diarizer = None
        if settings.stt_diarization == "pyannote":
            from app.services.providers.pyannote_diarizer import PyannoteDiarizer

            diarizer = PyannoteDiarizer(
                model=settings.diarization_model,
                token=settings.hf_token.get_secret_value() or None,
                offline=settings.airgapped,
                device=settings.diarization_device,
            )
        return FasterWhisperProvider(
            model_size_or_path=settings.faster_whisper_model,
            device=settings.faster_whisper_device,
            compute_type=settings.faster_whisper_compute_type,
            diarizer=diarizer,
            offline=settings.airgapped,
        )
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
    if settings.llm_provider == "ollama":
        from app.services.providers.ollama import OllamaProvider

        return OllamaProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            request_timeout_s=settings.llm_request_timeout_s,
        )
    from app.services.providers.fake import FakeLLMProvider

    return FakeLLMProvider()


def get_embedding_provider(settings: Settings):
    """SRCH-01: Local Ollama or Gemini embeddings."""
    from app.services.providers import embeddings

    if settings.llm_provider == "gemini":
        return embeddings.GeminiEmbeddingProvider(
            settings.gemini_api_key.get_secret_value(), settings.embedding_model
        )
    if settings.llm_provider == "ollama":
        return embeddings.OllamaEmbeddingProvider(base_url=settings.ollama_base_url)
    return embeddings.FakeEmbeddingProvider()
