"""Diagnose speech-to-text with the provider configured in backend/.env.

    ./meetwise check-stt path/to/recording.m4a        # the file is streamed in on stdin
    ./meetwise check-stt path/to/recording.m4a --show-text

Uploads the recording to the configured provider (AssemblyAI, or the offline fake), waits for
the transcript like the worker does, and prints the outcome: time taken, duration, number of
utterances and speakers, word count. --show-text also prints the first lines of the transcript
to this terminal only (nothing is logged or stored).
"""

import argparse
import asyncio
import sys
import time

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.providers import get_stt_provider
from app.services.providers.base import ProviderError, TranscriptionResult

POLL_S = 3.0
LIMIT_S = 15 * 60  # same order as the worker's transcription timeout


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
    started = time.monotonic()
    try:
        job_id = await stt.submit(audio)
        print(f"Uploaded; waiting for the transcript (checking every {POLL_S:.0f}s)…", flush=True)
        while (result := await stt.poll(job_id)) is None:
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
