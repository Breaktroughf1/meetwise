"""Local speaker detection with pyannote.audio (STT-03) for the faster-whisper provider.

Runs on the CPU build of PyTorch, fully offline once the model is in the Hugging Face cache
(HF_HOME, the worker's whisper-models volume). The model is gated: the first download needs a
Hugging Face token (HF_TOKEN) from an account that accepted its terms. pyannote's usage telemetry
is switched off before the library is imported.
"""

import logging
import os
import warnings
from typing import Any

from app.services.diarization import SpeakerTurn

log = logging.getLogger("meetwise.providers.pyannote")

DEFAULT_MODEL = "pyannote/speaker-diarization-community-1"
SAMPLE_RATE = 16_000

# One loaded pipeline per model per process (loading takes seconds).
_PIPELINES: dict[str, Any] = {}


class DiarizationUnavailable(Exception):
    """pyannote is not installed or the model could not be loaded."""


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
    return _PIPELINES[model]


class PyannoteDiarizer:
    def __init__(self, model: str = DEFAULT_MODEL, token: str | None = None, offline: bool = False):
        self.model = model
        self.token = token
        self.offline = offline

    def diarize(self, audio: Any) -> list[SpeakerTurn]:
        """Speaker turns for 16 kHz mono float32 samples (as decoded for faster-whisper)."""
        import torch

        pipeline = _load_pipeline(self.model, self.token, self.offline)
        waveform = torch.from_numpy(audio).float().unsqueeze(0)  # (channel, time)
        with warnings.catch_warnings():
            # pyannote's pooling warns on very short speech turns; harmless, and noisy in logs.
            warnings.filterwarnings("ignore", message=r"(?s).*degrees of freedom")
            output = pipeline({"waveform": waveform, "sample_rate": SAMPLE_RATE})
        # pyannote 4 returns DiarizeOutput; the exclusive view has one speaker at a time, which is
        # what a transcript line needs. Older pipelines return an Annotation directly.
        annotation = getattr(output, "exclusive_speaker_diarization", output)
        return [
            SpeakerTurn(int(turn.start * 1000), int(turn.end * 1000), str(speaker))
            for turn, _, speaker in annotation.itertracks(yield_label=True)
        ]
