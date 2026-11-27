"""Diagnose speech-to-text with the provider configured in backend/.env.

    ./meetwise check-stt path/to/recording.m4a        # the file is streamed in on stdin
    ./meetwise check-stt path/to/recording.m4a --show-text

Uploads the recording to the configured provider (local faster-whisper, AssemblyAI or the fake),
waits for the transcript like the worker does, and prints the outcome: time taken, duration,
number of utterances and speakers, word count. On the first local run it also reports the
speech-model download. --show-text also prints the first lines of the transcript
to this terminal only (nothing is logged or stored).
"""

import argparse
import asyncio
import os
import sys
import time
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.providers import get_stt_provider
from app.services.providers.base import ProviderError, TranscriptionResult

POLL_S = 3.0
LIMIT_S = 15 * 60  # same order as the worker's transcription timeout


def model_is_cached(model: str) -> bool:
    """Ask faster-whisper whether the model is already downloaded (no network call)."""
    try:
        from faster_whisper.utils import download_model

        download_model(model, local_files_only=True)
        return True
    except Exception:
        return False


def cache_mb() -> int:
    """Size of the Hugging Face cache (HF_HOME), partial downloads included."""
    root = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface"))
    files = (f for f in root.rglob("*") if f.is_file() and not f.is_symlink())
    return sum(f.stat().st_size for f in files) // 1_000_000


def summary(result: TranscriptionResult) -> str:
    speakers = sorted({u.speaker for u in result.utterances if u.speaker})
    return (
        f"{len(result.utterances)} utterances, {len(speakers)} speakers"
        f" ({', '.join(speakers) or '-'}), {result.word_count} words,"
        f" duration {result.duration_seconds if result.duration_seconds is not None else '?'}s"
    )


async def check(audio: bytes, show_text: bool) -> int:
    configure_logging()
    settings = get_settings()
    print(f"STT provider: {settings.stt_provider}  file size: {len(audio) / 1_000_000:.1f} MB")
    if not audio:
        print("FAIL  no audio received (usage: ./meetwise check-stt path/to/recording.m4a)")
        return 1
    if settings.stt_provider == "assemblyai" and not settings.assemblyai_api_key.get_secret_value():
        print(
            "FAIL  ASSEMBLYAI_API_KEY is empty in backend/.env (run ./meetwise up after setting it)"
        )
        return 1
    stt = get_stt_provider(settings)
    local = settings.stt_provider in ("faster-whisper", "whisper")
    model = settings.faster_whisper_model
    downloading = local and not model_is_cached(model)
    shown_mb = cache_mb() if downloading else 0
    if downloading:
        print(
            f"First run: downloading the speech model '{model}' (large-v3-turbo is about 1.6 GB)"
            " into the whisper-models volume. Later runs skip this.",
            flush=True,
        )
    started = time.monotonic()
    try:
        job_id = await stt.submit(audio)
        print(f"Uploaded; waiting for the transcript (checking every {POLL_S:.0f}s)…", flush=True)
        while (result := await stt.poll(job_id)) is None:
            if downloading:
                mb = cache_mb()
                if mb - shown_mb >= 50:
                    print(f"  model download: {mb} MB so far…", flush=True)
                    shown_mb = mb
            if time.monotonic() - started > LIMIT_S:
                print(f"FAIL  no transcript after {LIMIT_S // 60} minutes (the app shows E-STT-02)")
                return 1
            await asyncio.sleep(POLL_S)
    except ProviderError as exc:
        print(f"FAIL  provider error {exc.code}: {exc}")
        return 1
    print(f"PASS  transcript in {time.monotonic() - started:.0f}s: {summary(result)}")
    if not result.utterances:
        print("WARN  no speech detected (the app would show E-STT-03)")
    if show_text:
        print("----- first lines (your recording, this terminal only) -----")
        for u in result.utterances[:8]:
            print(f"{u.speaker or '?'}: {u.text}")
        print("-----")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--show-text", action="store_true")
    args = ap.parse_args()
    sys.exit(asyncio.run(check(sys.stdin.buffer.read(), args.show_text)))


if __name__ == "__main__":
    main()
