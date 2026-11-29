"""Systems benchmark for one recording: per-stage time, real-time factor, peak GPU memory (EVAL).

    ./meetwise bench path/to/meeting-30min.m4a            # streamed into the worker on stdin
    ./meetwise bench path/to/meeting-30min.m4a --no-llm   # speech stages only

Runs the same stages as the worker with the providers in backend/.env:
1. decode to 16 kHz mono;
2. transcription (faster-whisper, the worker's settings);
3. speaker detection, when on;
4. note generation with the configured LLM.

The models load before timing starts, and that load is reported separately as the cold start.
The speech models are released before note generation (as on an 8 GB GPU they do not fit next to
the LLM); a failed analysis is recorded, not fatal.
Prints a short table and one JSON line (prefixed "BENCH ") to collect into the paper's table.
Only numbers are printed, never transcript text.

Peak GPU memory is read from nvidia-smi every 0.2 s for the whole device, so it includes other
GPU users such as Ollama on the host. The idle baseline before loading is reported too.
"""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from datetime import date
from pathlib import Path

SAMPLE_RATE = 16_000
POLL_S = 0.2


def parse_nvidia_smi(output: str) -> int | None:
    """Total MiB used on all GPUs (nvidia-smi --query-gpu=memory.used, CSV, no units)."""
    values = [int(x) for x in output.split() if x.strip().isdigit()]
    return sum(values) if values else None


def read_gpu_mib() -> int | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(  # noqa: S603 - fixed arguments
            [exe, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_nvidia_smi(out)


class GpuSampler:
    """Polls GPU memory in a thread; `peak()` is the highest reading since the last reset."""

    def __init__(self, read: Callable[[], int | None] = read_gpu_mib, interval: float = POLL_S):
        self._read, self._interval = read, interval
        self._peak: int | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _sample(self) -> None:
        v = self._read()
        if v is not None and (self._peak is None or v > self._peak):
            self._peak = v

    def _run(self) -> None:
        while not self._stop.is_set():
            self._sample()
            self._stop.wait(self._interval)

    def start(self) -> "GpuSampler":
        self._thread.start()
        return self

    def reset(self) -> None:
        self._peak = None
        self._sample()

    def peak(self) -> int | None:
        self._sample()
        return self._peak

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


class Stages:
    """Wall time and peak GPU memory per stage."""

    def __init__(self, sampler: GpuSampler | None) -> None:
        self.sampler = sampler
        self.results: dict[str, dict[str, float | int | None]] = {}

    @contextmanager
    def stage(self, name: str):
        if self.sampler:
            self.sampler.reset()
        started = time.perf_counter()
        try:
            yield
        finally:
            self.results[name] = {
                "seconds": round(time.perf_counter() - started, 3),
                "peak_gpu_mib": self.sampler.peak() if self.sampler else None,
            }


def real_time_factor(seconds: float, audio_seconds: float) -> float | None:
    """Processing time divided by audio length: below 1 is faster than real time."""
    return round(seconds / audio_seconds, 4) if audio_seconds > 0 else None


def summary(audio_seconds: float, stages: dict, cold_start_s: float, baseline_mib, device) -> dict:
    stt_s = sum(stages[s]["seconds"] for s in ("decode", "transcribe", "diarize") if s in stages)
    peaks = [v["peak_gpu_mib"] for v in stages.values() if v["peak_gpu_mib"] is not None]
    return {
        "audio_seconds": round(audio_seconds, 1),
        "device": device,
        "cold_start_seconds": round(cold_start_s, 2),
        "stages": stages,
        "rtf_transcribe": real_time_factor(stages["transcribe"]["seconds"], audio_seconds),
        "rtf_speech_total": real_time_factor(stt_s, audio_seconds),
        "analyse_failed": stages.get("analyse", {}).get("failed"),
        "total_seconds": round(sum(v["seconds"] for v in stages.values()), 2),
        "gpu_idle_mib": baseline_mib,
        "gpu_peak_mib": max(peaks) if peaks else None,
    }


def run(path: Path, *, use_llm: bool) -> dict:
    from faster_whisper.audio import decode_audio

    from app.core.config import get_settings
    from app.services.analysis_pipeline import run_analysis
    from app.services.diarization import assign_speakers
    from app.services.prompts import PromptSegment
    from app.services.providers import get_llm_provider, get_stt_provider
    from app.services.providers.base import Utterance
    from app.services.providers.faster_whisper import TRANSCRIBE_KWARGS, FasterWhisperProvider

    settings = get_settings()
    stt = get_stt_provider(settings)
    if not isinstance(stt, FasterWhisperProvider):
        raise SystemExit("bench measures local transcription: set STT_PROVIDER=faster-whisper")

    if settings.llm_provider == "ollama":
        unload_ollama(settings.ollama_base_url, settings.ollama_model)  # start from a free GPU
    idle = read_gpu_mib()
    sampler = GpuSampler().start() if idle is not None else None
    try:
        started = time.perf_counter()
        model = stt._load_model()  # cold start: model load (and download, if not cached)
        if stt.diarizer is not None:
            stt.diarizer.diarize(_silence(1.0))  # loads the speaker model and moves it to the GPU
        cold = time.perf_counter() - started

        diarize_device = None
        st = Stages(sampler)
        with st.stage("decode"):
            samples = decode_audio(str(path), sampling_rate=SAMPLE_RATE)
        audio_seconds = len(samples) / SAMPLE_RATE
        with st.stage("transcribe"):
            segments, _info = model.transcribe(samples, **TRANSCRIBE_KWARGS)
            utterances = [
                Utterance(
                    start_ms=int(s.start * 1000),
                    end_ms=int(s.end * 1000),
                    speaker="Speaker 1",
                    text=s.text.strip(),
                )
                for s in segments
                if s.text.strip()
            ]
        if stt.diarizer is not None:
            with st.stage("diarize"):
                utterances = assign_speakers(utterances, stt.diarizer.diarize(samples))
            diarize_device = _diarize_device(stt)
        # The device the speech model really runs on (the provider falls back to the CPU quietly).
        device = getattr(getattr(model, "model", None), "device", None) or stt.device
        if use_llm:
            # Free the speech models first: on an 8 GB GPU, Whisper, the speaker model and a 7B
            # LLM do not fit together, and Ollama would spill to the CPU and time out.
            del model
            release_speech_models(stt)
            llm = get_llm_provider(settings)
            segs = [
                PromptSegment(i, u.start_ms, u.speaker, u.text) for i, u in enumerate(utterances)
            ]
            outcome = None
            with st.stage("analyse"):
                try:
                    outcome = asyncio.run(
                        run_analysis(
                            llm,
                            title="Benchmark",
                            meeting_date=date.today(),
                            participants=[],
                            segments=segs,
                        )
                    )
                except Exception as exc:  # record it; the speech numbers still count
                    analyse_error = type(exc).__name__
                else:
                    analyse_error = None
            st.results["analyse"]["llm_calls"] = outcome.llm_calls if outcome else None
            st.results["analyse"]["failed"] = analyse_error
        result = summary(audio_seconds, st.results, cold, idle, device)
        result.update(
            {
                "utterances": len(utterances),
                "speakers": len({u.speaker for u in utterances}),
                "whisper_model": stt.model_size,
                "diarize_device": diarize_device,
                "compute_type": stt.compute_type,
                "llm": getattr(get_llm_provider(settings), "model", None) if use_llm else None,
            }
        )
        return result
    finally:
        if sampler:
            sampler.stop()


def unload_ollama(base_url: str, model: str) -> None:
    """Ask Ollama to drop the LLM from the GPU (it reloads on the next request), so one run's
    model does not take the next run's speech memory. Best effort."""
    import httpx

    try:
        httpx.post(
            f"{base_url.rstrip('/')}/api/generate",
            json={"model": model, "keep_alive": 0},
            timeout=30,
        )
    except httpx.HTTPError:
        pass
    time.sleep(2)


def _diarize_device(stt) -> str | None:
    if stt.diarizer is None:
        return None
    from app.services.providers import pyannote_diarizer as pd

    return pd._DEVICES.get(getattr(stt.diarizer, "model", ""))


def release_speech_models(stt) -> None:
    """Drop the cached speech and speaker models and return their GPU memory."""
    import gc

    from app.services.providers import faster_whisper as fw
    from app.services.providers import pyannote_diarizer as pd

    stt._model = None
    fw._MODELS.clear()
    pd._PIPELINES.clear()
    pd._DEVICES.clear()
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()


def _silence(seconds: float):
    import numpy as np

    return np.zeros(int(seconds * SAMPLE_RATE), dtype=np.float32)


def print_table(r: dict) -> None:
    print(f"audio {r['audio_seconds']} s on {r['device']} · cold start {r['cold_start_seconds']} s")
    for name, v in r["stages"].items():
        gpu = f"{v['peak_gpu_mib']} MiB" if v["peak_gpu_mib"] is not None else "-"
        print(f"  {name:<11} {v['seconds']:>9.2f} s   peak GPU {gpu}")
    print(
        f"RTF transcribe {r['rtf_transcribe']} · speech total {r['rtf_speech_total']}"
        f" · GPU idle {r['gpu_idle_mib']} MiB, peak {r['gpu_peak_mib']} MiB"
    )
    print("BENCH " + json.dumps(r, separators=(",", ":")))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("file", nargs="?", type=Path, help="recording (default: read from stdin)")
    ap.add_argument("--no-llm", action="store_true", help="speech stages only")
    args = ap.parse_args(argv)
    os.environ.setdefault("PYANNOTE_METRICS_ENABLED", "false")
    if args.file:
        print_table(run(args.file, use_llm=not args.no_llm))
        return
    data = sys.stdin.buffer.read()
    if not data:
        raise SystemExit("no recording on stdin")
    with tempfile.NamedTemporaryFile(suffix=".audio") as tmp:
        tmp.write(data)
        tmp.flush()
        print_table(run(Path(tmp.name), use_llm=not args.no_llm))


if __name__ == "__main__":
    main()
