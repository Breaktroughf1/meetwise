"""Download the local speech models once, while online, into the model cache (HF_HOME, the
worker's whisper-models volume). After this the worker runs offline, also with AIRGAPPED=true.

    ./meetwise fetch-models

Fetches the faster-whisper model (FASTER_WHISPER_MODEL) and, when speaker detection is on
(STT_DIARIZATION=pyannote), the gated pyannote model with HF_TOKEN. This is an explicit admin
step, so it ignores AIRGAPPED. pyannote telemetry stays off.
"""

import os
import sys
import warnings

from app.core.config import get_settings


def fetch_whisper(model: str) -> None:
    from faster_whisper.utils import download_model

    print(f"Speech model '{model}': downloading if needed…", flush=True)
    path = download_model(model)
    print(f"OK    speech model ready ({path})")


def fetch_pyannote(model: str, token: str | None) -> bool:
    os.environ["PYANNOTE_METRICS_ENABLED"] = "false"
    try:
        with warnings.catch_warnings():  # audio is passed in memory; torchcodec is not needed
            warnings.filterwarnings("ignore", message=r"(?s).*torchcodec")
            from pyannote.audio import Pipeline
    except ImportError:
        print("FAIL  speaker detection is on but pyannote is not installed:")
        print("      run ./meetwise up --diarize (rebuilds the image with it)")
        return False
    if not token:
        print("NOTE  HF_TOKEN is empty in backend/.env; this only works if the model is cached")
    print(f"Speaker detection model '{model}': downloading if needed…", flush=True)
    try:
        pipeline = Pipeline.from_pretrained(model, token=token or None)
    except Exception as exc:  # gated without access, bad token, no network
        print(f"FAIL  {type(exc).__name__}: {(str(exc).splitlines() or [''])[0][:300]}")
        print("      Accept the model's terms on huggingface.co with the account of HF_TOKEN.")
        return False
    if pipeline is None:
        print("FAIL  no access to the model: accept its terms on huggingface.co, then retry")
        return False
    print("OK    speaker detection model ready")
    return True


def main() -> int:
    settings = get_settings()
    if settings.stt_provider not in ("faster-whisper", "whisper"):
        print(f"STT_PROVIDER is '{settings.stt_provider}': no local models to fetch.")
        return 0
    try:
        fetch_whisper(settings.faster_whisper_model)
    except Exception as exc:
        print(
            f"FAIL  speech model: {type(exc).__name__}: {(str(exc).splitlines() or [''])[0][:300]}"
        )
        return 1
    if settings.stt_diarization == "pyannote":
        token = settings.hf_token.get_secret_value() or None
        if not fetch_pyannote(settings.diarization_model, token):
            return 1
    else:
        print("Speaker detection is off (STT_DIARIZATION=off): skipped its model.")
    print("Done. The worker can now run offline (AIRGAPPED=true).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
