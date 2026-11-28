"""Local speaker detection with pyannote.audio (STT-03) for the faster-whisper provider.

Runs on the GPU when the image has the CUDA build of PyTorch and a GPU is visible (./meetwise up
--gpu --diarize), otherwise on the CPU. Fully offline once the model is in the Hugging Face cache
(HF_HOME, the worker's whisper-models volume). The model is gated: the first download needs a
Hugging Face token (HF_TOKEN) from an account that accepted its terms. pyannote's usage telemetry
is switched off before the library is imported.
"""

import logging
import os
import warnings
from typing import Any, Literal

from app.services.diarization import SpeakerTurn

log = logging.getLogger("meetwise.providers.pyannote")

DEFAULT_MODEL = "pyannote/speaker-diarization-community-1"
SAMPLE_RATE = 16_000

# One loaded pipeline per model per process (loading takes seconds), with the device it runs on.
_PIPELINES: dict[str, Any] = {}
_DEVICES: dict[str, str] = {}

Device = Literal["auto", "cpu", "cuda"]


class DiarizationUnavailable(Exception):
    """pyannote is not installed or the model could not be loaded."""


def _detail(exc: BaseException) -> str:
    """First line of a library error (CUDA, files), for diagnostics; never meeting content."""
    return (str(exc).strip().splitlines() or [""])[0][:300]


def _pick_device(requested: Device) -> str:
    """cuda when asked for (or auto) and the installed PyTorch can use a GPU, else cpu."""
    if requested == "cpu":
        return "cpu"
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if requested == "cuda":
        log.warning("speaker detection cannot use the GPU; using the CPU")
    return "cpu"


def _to_device(model: str, device: str) -> str:
    """Move the cached pipeline to `device`; on failure it stays on the CPU. Returns the device."""
    if _DEVICES.get(model, "cpu") == device:
        return device
    import torch

    try:
        _PIPELINES[model].to(torch.device(device))
    except Exception as exc:  # CUDA init/memory errors: speaker detection still works on the CPU
        log.warning(
            "speaker detection cannot use the GPU; using the CPU",
            extra={"error_type": type(exc).__name__, "error_detail": _detail(exc)},
        )
        if device == "cpu":  # pragma: no cover - moving to the CPU does not fail
            raise
        return _to_device(model, "cpu")
    _DEVICES[model] = device
    return device


def _load_pipeline(model: str, token: str | None, offline: bool) -> Any:
    if model not in _PIPELINES:
        os.environ["PYANNOTE_METRICS_ENABLED"] = "false"  # no telemetry, ever (zero egress)
        if offline:  # air-gapped: use the cached model only, never call the Hub
            os.environ["HF_HUB_OFFLINE"] = "1"
            try:  # the library reads the variable at import, which has usually happened by now
                import huggingface_hub.constants as hf_constants

                hf_constants.HF_HUB_OFFLINE = True
            except ImportError:  # pragma: no cover - comes with faster-whisper
                pass
        try:
            with warnings.catch_warnings():
                # Audio is passed in memory, so torchcodec's file decoding is never needed.
                warnings.filterwarnings("ignore", message=r"(?s).*torchcodec")
                from pyannote.audio import Pipeline
        except ImportError as exc:
            raise DiarizationUnavailable("pyannote.audio is not installed") from exc
        log.info("loading speaker detection model", extra={"model": model})
        pipeline = Pipeline.from_pretrained(model, token=token or None)
        if pipeline is None:  # gated model without access
            raise DiarizationUnavailable("speaker detection model not available")
        _PIPELINES[model] = pipeline
        _DEVICES[model] = "cpu"
    return _PIPELINES[model]


class PyannoteDiarizer:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        token: str | None = None,
        offline: bool = False,
        device: Device = "auto",
    ):
        self.model = model
        self.token = token
        self.offline = offline
        self.device = device

    def diarize(self, audio: Any) -> list[SpeakerTurn]:
        """Speaker turns for 16 kHz mono float32 samples (as decoded for faster-whisper)."""
        import torch

        first_load = self.model not in _PIPELINES
        pipeline = _load_pipeline(self.model, self.token, self.offline)
        device = _to_device(self.model, _pick_device(self.device))
        if first_load:
            log.info("speaker detection model ready", extra={"model": self.model, "device": device})
        waveform = torch.from_numpy(audio).float().unsqueeze(0)  # (channel, time)
        try:
            output = self._run(pipeline, waveform)
        except RuntimeError as exc:  # e.g. GPU out of memory next to Ollama: retry on the CPU
            if device != "cuda":
                raise
            log.warning(
                "speaker detection failed on the GPU; retrying on the CPU",
                extra={"error_type": type(exc).__name__, "error_detail": _detail(exc)},
            )
            _to_device(self.model, "cpu")
            output = self._run(pipeline, waveform)
        # pyannote 4 returns DiarizeOutput; the exclusive view has one speaker at a time, which is
        # what a transcript line needs. Older pipelines return an Annotation directly.
        annotation = getattr(output, "exclusive_speaker_diarization", output)
        return [
            SpeakerTurn(int(turn.start * 1000), int(turn.end * 1000), str(speaker))
            for turn, _, speaker in annotation.itertracks(yield_label=True)
        ]

    @staticmethod
    def _run(pipeline: Any, waveform: Any) -> Any:
        with warnings.catch_warnings():
            # pyannote's pooling warns on very short speech turns; harmless, and noisy in logs.
            warnings.filterwarnings("ignore", message=r"(?s).*degrees of freedom")
            return pipeline({"waveform": waveform, "sample_rate": SAMPLE_RATE})
