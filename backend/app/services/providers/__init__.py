"""Provider selection by STT_PROVIDER / LLM_PROVIDER (docs/08 §6)."""

from app.core.config import Settings
from app.services.providers.base import TranscriptionProvider


def get_stt_provider(settings: Settings) -> TranscriptionProvider:
    if settings.stt_provider == "assemblyai":
        from app.services.providers.assemblyai import AssemblyAIProvider

        return AssemblyAIProvider(settings.assemblyai_api_key)
    from app.services.providers.fake import FakeTranscriptionProvider

    return FakeTranscriptionProvider()
