"""Faster-Whisper local speech-to-text provider for 100% offline air-gapped transcription.

Runs CTranslate2-accelerated Whisper models (default: large-v3-turbo) on the local NVIDIA GPU.
No network calls, zero data egress.
"""

import asyncio
import logging
import tempfile
import uuid
from pathlib import Path

from app.services.providers.base import ProviderError, TranscriptionResult, Utterance

log = logging.getLogger("meetwise.providers.faster_whisper")

DEFAULT_MODEL = "large-v3-turbo"
DEFAULT_DEVICE = "cuda"
DEFAULT_COMPUTE_TYPE = "int8_float16"  # Fits in ~1.2 GB VRAM on RTX 3070


class FasterWhisperProvider:
    name = "faster-whisper"

    def __init__(
        self,
        model_size_or_path: str = DEFAULT_MODEL,
        device: str = DEFAULT_DEVICE,
        compute_type: str = DEFAULT_COMPUTE_TYPE,
    ) -> None:
        self.model_size = model_size_or_path
        self.device = device
        self.compute_type = compute_type
        self._model = None
        self._tasks: dict[str, asyncio.Task[TranscriptionResult]] = {}

    def _load_model(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel

                log.info(
                    "loading faster-whisper model",
                    extra={"model": self.model_size, "device": self.device, "compute_type": self.compute_type},
                )
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
            except Exception as exc:
                log.error("failed to load faster-whisper model", extra={"error": str(exc)})
                raise ProviderError(
                    "E-STT-01",
                    f"Could not load local faster-whisper model '{self.model_size}'. Ensure faster-whisper is installed.",
                ) from exc
        return self._model

    def _transcribe_sync(self, audio_bytes: bytes, word_hints: list[str] | None = None) -> TranscriptionResult:
        model = self._load_model()
        initial_prompt = ", ".join(word_hints) if word_hints else None

        # Write to temporary file for libsndfile / ffmpeg decoding
        with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        try:
            segments, info = model.transcribe(
                str(tmp_path),
                beam_size=5,
                initial_prompt=initial_prompt,
                word_timestamps=True,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=500),
            )

            utterances: list[Utterance] = []
            speaker_idx = 1
            for seg in segments:
                text = seg.text.strip()
                if not text:
                    continue
                start_ms = int(seg.start * 1000)
                end_ms = int(seg.end * 1000)
                utterances.append(
                    Utterance(
                        start_ms=start_ms,
                        end_ms=end_ms,
                        speaker=f"Speaker {speaker_idx}",
                        text=text,
                    )
                )

            duration = int(info.duration) if info and info.duration else 0
            return TranscriptionResult(utterances=utterances, duration_seconds=duration)
        except Exception as exc:
            log.error("local transcription failed", extra={"error": str(exc)})
            raise ProviderError("E-STT-01", f"Local transcription failed: {exc}") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    async def submit(self, audio: bytes, *, word_hints: list[str] | None = None) -> str:
        """Enqueue local transcription in a background thread."""
        job_id = str(uuid.uuid4())
        loop = asyncio.get_running_loop()
        task = loop.run_in_executor(None, self._transcribe_sync, audio, word_hints)
        self._tasks[job_id] = task
        return job_id

    async def poll(self, job_id: str) -> TranscriptionResult | None:
        """Check if background transcription task completed."""
        task = self._tasks.get(job_id)
        if task is None:
            raise ProviderError("E-STT-01", f"Unknown job id: {job_id}")

        if not task.done():
            return None

        # Task finished: clean up and return or raise
        self._tasks.pop(job_id, None)
        try:
            return await task
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError("E-STT-01", f"Local transcription failed: {exc}") from exc
