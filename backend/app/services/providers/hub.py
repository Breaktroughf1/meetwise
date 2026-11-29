"""Hugging Face Hub offline switch, shared by the local speech providers (AIRGAPPED=true)."""

import os


def go_offline() -> None:
    """Use cached models only and never call the Hub. The library reads HF_HUB_OFFLINE at import,
    which has usually happened by now, so its constant is set too."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        import huggingface_hub.constants as hf_constants

        hf_constants.HF_HUB_OFFLINE = True
    except ImportError:  # pragma: no cover - comes with faster-whisper
        pass


def is_offline() -> bool:
    return os.environ.get("HF_HUB_OFFLINE", "").strip().lower() in ("1", "true", "yes", "on")
