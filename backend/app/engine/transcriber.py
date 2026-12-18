from __future__ import annotations

import ctypes
import logging
from pathlib import Path

from app.config import WHISPER_DEVICE, WHISPER_MODEL
from app.models import WordTimestamp

logger = logging.getLogger(__name__)

_whisper_instance = None
_active_model_name = WHISPER_MODEL


def _cuda_runtime_available() -> bool:
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() <= 0:
            return False
        ctypes.CDLL("cublas64_12.dll")
        return True
    except Exception:
        return False


def _select_device_and_compute() -> tuple[str, str]:
    if WHISPER_DEVICE == "cpu":
        return "cpu", "int8"
    if WHISPER_DEVICE == "cuda":
        return "cuda", "float16"
    if _cuda_runtime_available():
        return "cuda", "float16"
    return "cpu", "int8"


def get_whisper_model(force_cpu: bool = False):
    global _whisper_instance, _active_model_name
    if _whisper_instance is not None and not force_cpu:
        return _whisper_instance, _active_model_name

    from faster_whisper import WhisperModel

    device, compute_type = ("cpu", "int8") if force_cpu else _select_device_and_compute()
    try:
        logger.info("Loading faster-whisper %s on %s (%s)", WHISPER_MODEL, device, compute_type)
        _whisper_instance = WhisperModel(WHISPER_MODEL, device=device, compute_type=compute_type)
        _active_model_name = f"{WHISPER_MODEL} ({device})"
    except Exception as exc:
        logger.warning("CUDA Whisper load failed (%s); falling back to cpu int8", exc)
        _whisper_instance = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        _active_model_name = f"{WHISPER_MODEL} (cpu)"
    return _whisper_instance, _active_model_name


def _run_transcribe(model, wav_path: Path, initial_prompt: str | None) -> tuple[str, list[WordTimestamp]]:
    segments, _info = model.transcribe(
        str(wav_path),
        language="en",
        word_timestamps=True,
        vad_filter=False,
        condition_on_previous_text=False,
        initial_prompt=initial_prompt,
    )
    words: list[WordTimestamp] = []
    text_parts: list[str] = []
    for seg in segments:
        if seg.text:
            text_parts.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                tok = (w.word or "").strip()
                if not tok:
                    continue
                words.append(
                    WordTimestamp(
                        word=tok,
                        start=round(float(w.start), 3),
                        end=round(max(float(w.start) + 0.02, float(w.end)), 3),
                        probability=round(float(getattr(w, "probability", 1.0)), 3),
                    )
                )
    return " ".join(text_parts).strip(), words


def transcribe_with_timestamps(
    wav_path: Path,
    jargon_terms: list[str] | None = None,
) -> tuple[str, list[WordTimestamp], str]:
    """Transcribe audio locally with millisecond word timestamps and jargon initial_prompt biasing.

    IMPORTANT: vad_filter=False keeps mid-clause hesitation silences intact in word gaps.
    Automatically falls back from CUDA to CPU int8 if CUDA runtime libs (cublas64_12.dll) are absent.
    """
    initial_prompt = None
    if jargon_terms:
        deduped = []
        seen = set()
        for t in jargon_terms:
            clean = t.strip()
            if clean and clean.lower() not in seen:
                deduped.append(clean)
                seen.add(clean.lower())
        if deduped:
            initial_prompt = "Technical terms: " + ", ".join(deduped[:24]) + "."

    model, model_label = get_whisper_model()
    try:
        transcript, words = _run_transcribe(model, wav_path, initial_prompt)
    except RuntimeError as exc:
        msg = str(exc).lower()
        if "cuda" in msg or "cublas" in msg or "cudnn" in msg:
            logger.warning("CUDA inference failed (%s); switching permanently to cpu int8", exc)
            model, model_label = get_whisper_model(force_cpu=True)
            transcript, words = _run_transcribe(model, wav_path, initial_prompt)
        else:
            raise
    return transcript, words, model_label
