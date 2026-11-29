"""Faster-Whisper local speech-to-text provider for 100% offline air-gapped transcription.

Runs CTranslate2-accelerated Whisper models (default: large-v3-turbo) on the local NVIDIA GPU.
No network calls, zero data egress.
"""

import asyncio
import logging
import os
import tempfile
import uuid
from pathlib import Path
from typing import Protocol

from app.services.diarization import SpeakerTurn, assign_speakers
from app.services.providers.base import ProviderError, TranscriptionResult, Utterance
from app.services.providers.hub import go_offline, is_offline


class Diarizer(Protocol):
    def diarize(self, audio: object) -> list[SpeakerTurn]: ...


log = logging.getLogger("meetwise.providers.faster_whisper")

DEFAULT_MODEL = "large-v3-turbo"
DEFAULT_DEVICE = "cuda"
DEFAULT_COMPUTE_TYPE = "int8_float16"  # Fits in ~1.2 GB VRAM on RTX 3070


# Decoding settings, shared with scripts/bench.py so benchmark numbers match the product.
TRANSCRIBE_KWARGS: dict[str, object] = {
    "beam_size": 5,
    "word_timestamps": True,
    "vad_filter": True,
    "vad_parameters": {"min_silence_duration_ms": 500},
}


def _detail(exc: BaseException) -> str:
    """First line of a model/library error (CUDA, files, Hub), for diagnostics. These errors come
    from loading models and libraries, never from meeting content."""
    return (str(exc).strip().splitlines() or [""])[0][:300]


# One loaded model per (model, device, compute type) per process: the worker builds a provider for
# every job, and loading large-v3-turbo takes seconds and ~1.6 GB of memory.
_MODELS: dict[tuple[str, str, str], object] = {}
CPU_COMPUTE_TYPE = "int8"


def _no_onnx_telemetry() -> None:
    """faster-whisper's voice-activity filter runs on onnxruntime, whose builds send telemetry to
    Microsoft (1DS). The library reads ORT_DISABLE_TELEMETRY when it starts, so the variable is set
    before the import (the image sets it too); the call below covers an already-loaded library."""
    os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
    try:
        import onnxruntime

        onnxruntime.disable_telemetry_events()
    except Exception:  # pragma: no cover - optional dependency or older build
        log.debug("could not switch off onnxruntime telemetry")


def _load_whisper(model: str, device: str, compute_type: str):
    key = (model, device, compute_type)
    if key not in _MODELS:
        _no_onnx_telemetry()
        from faster_whisper import WhisperModel

        log.info(
            "loading faster-whisper model",
            extra={"model": model, "device": device, "compute_type": compute_type},
        )
        # Air-gapped: cached model only (otherwise the load asks the Hub for the latest revision).
        _MODELS[key] = WhisperModel(
            model, device=device, compute_type=compute_type, local_files_only=is_offline()
        )
        log.info(
            "faster-whisper model ready",
            extra={"model": model, "device": device, "compute_type": compute_type},
        )
    return _MODELS[key]


class FasterWhisperProvider:
    name = "faster-whisper"
    # Jobs live in this process only: after a worker restart they are submitted again, not resumed.
    resumable = False

    def __init__(
        self,
        model_size_or_path: str = DEFAULT_MODEL,
        device: str = DEFAULT_DEVICE,
        compute_type: str = DEFAULT_COMPUTE_TYPE,
        diarizer: "Diarizer | None" = None,
        offline: bool = False,
    ) -> None:
        self.diarizer = diarizer  # STT-03: optional local speaker detection (pyannote)
        self.offline = offline  # AIRGAPPED=true: never call the Hugging Face Hub
        self.model_size = model_size_or_path
        self.device = device
        self.compute_type = compute_type
        self._model = None
        self._tasks: dict[str, asyncio.Future[TranscriptionResult]] = {}

    def _load_model(self):
        if self._model is not None:
            return self._model
        try:
            import faster_whisper  # noqa: F401
        except ImportError as exc:
            log.error("faster-whisper is not installed in this image")
            raise ProviderError("E-STT-01", "faster-whisper is not installed") from exc
        if self.offline:
            go_offline()
        try:
            self._model = _load_whisper(self.model_size, self.device, self.compute_type)
        except OSError as exc:
            # Download, network or file-system problems (e.g. no network to Hugging Face, a
            # read-only cache): the CPU would fail the same way, so report it.
            log.error(
                "failed to load faster-whisper model",
                extra={
                    "error_type": type(exc).__name__,
                    "error_detail": _detail(exc),
                    "stage": "model download or files",
                },
            )
            raise ProviderError("E-STT-01", "Could not load the local speech model") from exc
        except Exception as exc:
            if self.device == "cpu":
                log.error(
                    "failed to load faster-whisper model",
                    extra={"error_type": type(exc).__name__, "error_detail": _detail(exc)},
                )
                raise ProviderError("E-STT-01", "Could not load the local speech model") from exc
            # No usable GPU (no NVIDIA runtime in the container, or missing CUDA/cuDNN libraries):
            # transcribe on the CPU instead of failing every recording.
            log.warning(
                "faster-whisper could not use the GPU; falling back to CPU",
                extra={"error_type": type(exc).__name__, "error_detail": _detail(exc)},
            )
            try:
                self._model = _load_whisper(self.model_size, "cpu", CPU_COMPUTE_TYPE)
            except Exception as cpu_exc:
                log.error(
                    "failed to load faster-whisper model",
                    extra={"error_type": type(cpu_exc).__name__, "error_detail": _detail(cpu_exc)},
                )
                raise ProviderError(
                    "E-STT-01", "Could not load the local speech model"
                ) from cpu_exc
        return self._model

    def _transcribe_sync(
        self, audio_bytes: bytes, word_hints: list[str] | None = None
    ) -> TranscriptionResult:
        model = self._load_model()
        initial_prompt = ", ".join(word_hints) if word_hints else None

        # Write to temporary file for libsndfile / ffmpeg decoding
        with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        try:
            source: object = str(tmp_path)
            if self.diarizer is not None:
                # Decode once (16 kHz mono) and give the same samples to both models.
                from faster_whisper.audio import decode_audio

                source = decode_audio(str(tmp_path), sampling_rate=16_000)
            segments, info = model.transcribe(
                source, initial_prompt=initial_prompt, **TRANSCRIBE_KWARGS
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
            if self.diarizer is not None and utterances:
                utterances = self._label_speakers(source, utterances)
            return TranscriptionResult(utterances=utterances, duration_seconds=duration)
        except Exception as exc:
            log.error("local transcription failed", extra={"error": str(exc)})
            raise ProviderError("E-STT-01", f"Local transcription failed: {exc}") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    def _label_speakers(self, samples: object, utterances: list[Utterance]) -> list[Utterance]:
        """STT-03: speaker labels from local diarization. A failure keeps the transcript with a
        single speaker rather than failing the meeting (labels are never claimed if unavailable)."""
        try:
            turns = self.diarizer.diarize(samples)  # type: ignore[union-attr]
        except Exception as exc:
            log.warning(
                "speaker detection failed; transcript keeps one speaker",
                extra={"error_type": type(exc).__name__, "error_detail": _detail(exc)},
            )
            return utterances
        labelled = assign_speakers(utterances, turns)
        log.info(
            "speaker detection done",
            extra={"provider": "pyannote", "speakers": len({u.speaker for u in labelled})},
        )
        return labelled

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
