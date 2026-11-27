"""faster-whisper decodes uploads with PyAV. A PyAV release can break that API (PyAV 19 removed
`metadata_errors`, which faster-whisper 1.2.1 still passes), so decode real audio here, without
a speech model."""

import io
import math
import struct
import wave

import av
import numpy as np
from faster_whisper.audio import decode_audio

RATE = 16000


def _tone_wav(seconds: float = 1.0) -> io.BytesIO:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        frames = (
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / RATE)))
            for i in range(int(RATE * seconds))
        )
        w.writeframes(b"".join(frames))
    buf.seek(0)
    return buf


def _tone_mp4(seconds: float = 1.0) -> io.BytesIO:
    """An MP4 with an AAC audio track, like a recorded video call."""
    buf = io.BytesIO()
    with av.open(buf, mode="w", format="mp4") as out:
        stream = out.add_stream("aac", rate=RATE)
        samples = (np.sin(2 * np.pi * 440 * np.arange(int(RATE * seconds)) / RATE) * 0.3).astype(
            np.float32
        )
        frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format="fltp", layout="mono")
        frame.sample_rate = RATE
        for packet in stream.encode(frame):
            out.mux(packet)
        for packet in stream.encode(None):
            out.mux(packet)
    buf.seek(0)
    return buf


def test_decodes_wav() -> None:
    audio = decode_audio(_tone_wav())
    assert abs(len(audio) - RATE) < RATE * 0.05


def test_decodes_mp4_audio_track() -> None:
    audio = decode_audio(_tone_mp4())
    assert len(audio) > RATE * 0.8
