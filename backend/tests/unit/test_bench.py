"""EVAL systems benchmark (scripts/bench.py): measurements, without real models or a GPU."""

from types import SimpleNamespace

import numpy as np

from scripts import bench


def test_parse_nvidia_smi_sums_gpus() -> None:
    assert bench.parse_nvidia_smi("1234\n") == 1234
    assert bench.parse_nvidia_smi("1000\n2000\n") == 3000
    assert bench.parse_nvidia_smi("") is None
    assert bench.parse_nvidia_smi("[N/A]") is None


def test_sampler_keeps_the_peak_and_resets() -> None:
    readings = iter([100, 900, 300, 50, 60])
    s = bench.GpuSampler(read=lambda: next(readings, 60), interval=60)
    for _ in range(3):
        s._sample()
    assert s.peak() == 900
    s.reset()
    assert s.peak() == 60


def test_real_time_factor_and_summary() -> None:
    assert bench.real_time_factor(30, 600) == 0.05
    assert bench.real_time_factor(1, 0) is None
    stages = {
        "decode": {"seconds": 2.0, "peak_gpu_mib": None},
        "transcribe": {"seconds": 30.0, "peak_gpu_mib": 2000},
        "diarize": {"seconds": 8.0, "peak_gpu_mib": 3000},
        "analyse": {"seconds": 60.0, "peak_gpu_mib": 7000},
    }
    r = bench.summary(600, stages, 12.5, 400, "cuda")
    assert r["rtf_transcribe"] == 0.05 and r["rtf_speech_total"] == round(40 / 600, 4)
    assert r["gpu_peak_mib"] == 7000 and r["total_seconds"] == 100.0


def test_run_times_every_stage_without_printing_text(monkeypatch, capsys) -> None:
    """The real pipeline functions with a fake speech model and the fake LLM."""
    from app.services.providers import faster_whisper as fw

    class Model:
        device = "cpu"

        def transcribe(self, samples, **kw):
            assert kw == fw.TRANSCRIBE_KWARGS  # same decoding settings as the product
            segs = [SimpleNamespace(start=0.0, end=2.0, text=" secret words ")]
            return iter(segs), SimpleNamespace(duration=4.0)

    class Diarizer:
        def diarize(self, samples):
            from app.services.diarization import SpeakerTurn

            return [SpeakerTurn(0, 2000, "A")]

    provider = fw.FasterWhisperProvider(device="cpu", diarizer=Diarizer())
    monkeypatch.setattr(provider, "_load_model", lambda: Model())
    monkeypatch.setattr("app.services.providers.get_stt_provider", lambda s: provider)
    monkeypatch.setattr(
        "faster_whisper.audio.decode_audio", lambda p, sampling_rate: np.zeros(64_000)
    )
    monkeypatch.setattr(bench, "read_gpu_mib", lambda: None)

    r = bench.run(bench.Path("x.m4a"), use_llm=True)
    assert set(r["stages"]) == {"decode", "transcribe", "diarize", "analyse"}
    assert r["audio_seconds"] == 4.0 and r["utterances"] == 1 and r["speakers"] == 1
    assert r["gpu_peak_mib"] is None and r["stages"]["analyse"]["llm_calls"] >= 1
    bench.print_table(r)
    out = capsys.readouterr().out
    assert "BENCH {" in out and "secret" not in out


def test_ollama_is_unloaded_before_each_run(monkeypatch) -> None:
    """One run's LLM must not hold the next run's speech memory (8 GB GPU)."""
    calls = []

    class Resp:
        status_code = 200

    def post(url, json, timeout):
        calls.append((url, json))
        return Resp()

    monkeypatch.setattr("httpx.post", post)
    monkeypatch.setattr(bench.time, "sleep", lambda s: None)
    bench.unload_ollama("http://host.docker.internal:11434/", "qwen2.5:7b-instruct-q4_K_M")
    assert calls == [
        (
            "http://host.docker.internal:11434/api/generate",
            {"model": "qwen2.5:7b-instruct-q4_K_M", "keep_alive": 0},
        )
    ]
