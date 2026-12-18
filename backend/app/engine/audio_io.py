from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np


def _find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    raise RuntimeError("ffmpeg is required on PATH for audio conversion")


def convert_to_wav16k(input_path: Path, output_path: Path) -> Path:
    """Convert any browser/user audio (.webm, .ogg, .mp3, .m4a, .wav) to 16kHz mono PCM WAV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _find_ffmpeg()
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise ValueError(f"ffmpeg conversion failed: {proc.stderr[-300:]}")
    return output_path


def load_wav_mono(wav_path: Path) -> tuple[np.ndarray, int]:
    """Read a 16-bit PCM WAV file into float32 samples normalized to [-1, 1]."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())
    if sampwidth == 2:
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        data = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth}")
    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)
    return data, sr


def get_duration_s(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def save_wav_slice(wav_path: Path, output_path: Path, start_s: float, end_s: float) -> Path:
    """Slice a clean PCM WAV segment clamped to file bounds for instant 3-second replay."""
    samples, sr = load_wav_mono(wav_path)
    duration = len(samples) / float(sr)
    s = max(0.0, min(duration, start_s))
    e = max(s + 0.2, min(duration, end_s))
    i0 = int(round(s * sr))
    i1 = int(round(e * sr))
    clipped = np.clip(samples[i0:i1], -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return output_path


def compute_waveform_peaks(samples: np.ndarray, bins: int = 160) -> list[float]:
    if len(samples) == 0 or bins <= 0:
        return []
    chunk = max(1, len(samples) // bins)
    peaks: list[float] = []
    for i in range(0, len(samples), chunk):
        seg = samples[i : i + chunk]
        if len(seg) == 0:
            break
        peaks.append(round(float(np.max(np.abs(seg))), 4))
        if len(peaks) >= bins:
            break
    mx = max(peaks) if peaks else 1.0
    if mx > 0:
        peaks = [round(p / mx, 4) for p in peaks]
    return peaks
