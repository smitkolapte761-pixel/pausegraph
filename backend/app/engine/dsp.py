from __future__ import annotations

import math
import re
from statistics import median

import numpy as np

from app.config import (
    BREATH_BOUNDARY_ALLOW_MULT,
    HARD_STUMBLE_PAUSE_S,
    MID_CLAUSE_PAUSE_ABS_MIN_S,
    MID_CLAUSE_PAUSE_MULT,
    MIN_SILENCE_S,
    RMS_FRAME_MS,
    WPM_COLLAPSE_RATIO,
    WPM_WINDOW_WORDS,
)
from app.engine.audio_io import compute_waveform_peaks
from app.models import (
    DSPProfile,
    DisfluencyEvent,
    SilenceInterval,
    WordTimestamp,
    WpmPoint,
)

FILLER_WORDS = {"uh", "um", "uhh", "umm", "er", "erm", "hmm", "hm"}
REPAIR_PHRASES = [
    ("i", "mean"),
    ("wait", "no"),
    ("uh", "wait"),
    ("um", "wait"),
    ("let", "me", "think"),
    ("actually", "no"),
    ("no", "wait"),
    ("sorry", "i"),
    ("or", "rather"),
]

NON_BOUNDARY_END_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "at", "by", "for", "with", "from", "into", "via", "as", "and",
    "or", "but", "that", "which", "who", "it", "its", "this", "these", "those",
    "can", "will", "would", "could", "should", "has", "have", "had", "does",
}


def _norm_tok(word: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", word.lower())


def _is_sentence_end(word: str) -> bool:
    stripped = word.rstrip()
    if stripped.endswith("..."):
        return False  # Ellipsis denotes mid-clause trailing stall, not finished sentence
    if not stripped.endswith((".", "?", "!")):
        return False
    if _norm_tok(stripped) in NON_BOUNDARY_END_WORDS:
        return False  # Whisper often inserts '.' before a mid-clause pause after 'is'/'with'/'are'
    return True


def _trimmed_median(values: list[float], default: float) -> float:
    if not values:
        return default
    s = sorted(values)
    if len(s) >= 10:
        trim = max(1, len(s) // 10)
        s = s[trim:-trim]
    return float(median(s)) if s else default


def detect_rms_silences(
    samples: np.ndarray,
    sr: int,
    frame_ms: int = RMS_FRAME_MS,
    min_silence_s: float = MIN_SILENCE_S,
) -> tuple[list[tuple[float, float]], float, float]:
    """Return (silence_intervals, noise_floor_rms, snr_db) via adaptive energy thresholding."""
    if len(samples) == 0 or sr <= 0:
        return [], 0.0, 0.0
    frame_len = max(1, int(sr * frame_ms / 1000.0))
    n_frames = len(samples) // frame_len
    if n_frames == 0:
        return [], 0.0, 0.0

    trimmed = samples[: n_frames * frame_len].reshape(n_frames, frame_len)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-12)
    noise_floor = float(np.percentile(rms, 10))
    speech_level = float(np.percentile(rms, 80))
    snr_db = 20.0 * math.log10(max(speech_level, 1e-6) / max(noise_floor, 1e-6))
    snr_db = max(0.0, min(60.0, snr_db))

    # Adaptive threshold prevents room/fan hum from masking real pauses
    threshold = max(0.006, min(speech_level * 0.22, max(noise_floor * 2.4, speech_level * 0.14)))
    silent = rms < threshold

    intervals: list[tuple[float, float]] = []
    start_idx: int | None = None
    for idx, is_sil in enumerate(silent):
        if is_sil and start_idx is None:
            start_idx = idx
        elif not is_sil and start_idx is not None:
            dur = (idx - start_idx) * (frame_ms / 1000.0)
            if dur >= min_silence_s:
                intervals.append((round(start_idx * frame_ms / 1000.0, 3), round(idx * frame_ms / 1000.0, 3)))
            start_idx = None
    if start_idx is not None:
        dur = (n_frames - start_idx) * (frame_ms / 1000.0)
        if dur >= min_silence_s:
            intervals.append((round(start_idx * frame_ms / 1000.0, 3), round(n_frames * frame_ms / 1000.0, 3)))
    return intervals, round(noise_floor, 5), round(snr_db, 1)


def _find_nearest_words(start: float, end: float, words: list[WordTimestamp]) -> tuple[str, str]:
    before = ""
    after = ""
    for w in words:
        if w.end <= start + 0.25:
            before = w.word
        elif w.start >= end - 0.25 and not after:
            after = w.word
            break
    return before, after


def _has_interior_overlap(s0: float, s1: float, rms_silences: list[tuple[float, float]], duration: float) -> bool:
    # Ignore leading/trailing file padding silence
    if s0 < 0.20 or s1 > duration - 0.25:
        return False
    return (s1 - s0) >= MIN_SILENCE_S


def analyze_dsp(
    samples: np.ndarray,
    sr: int,
    words: list[WordTimestamp],
    *,
    mid_clause_mult: float = MID_CLAUSE_PAUSE_MULT,
    mid_clause_abs_min: float = MID_CLAUSE_PAUSE_ABS_MIN_S,
    hard_stumble_pause: float = HARD_STUMBLE_PAUSE_S,
    wpm_collapse_ratio: float = WPM_COLLAPSE_RATIO,
) -> DSPProfile:
    """Compute speaker-normalized acoustic silence spikes, local WPM curve, and disfluencies."""
    duration_s = round(len(samples) / float(sr), 3) if sr > 0 else 0.0
    waveform_peaks = compute_waveform_peaks(samples, bins=160)
    rms_silences, noise_floor, snr_db = detect_rms_silences(samples, sr)

    if not words:
        return DSPProfile(
            duration_s=duration_s,
            word_count=0,
            noise_floor_rms=noise_floor,
            snr_db=snr_db,
            baseline_wpm=0.0,
            baseline_pause_s=0.18,
            baseline_boundary_pause_s=0.45,
            waveform_peaks=waveform_peaks,
        )

    # 1. Measure word-level inter-word gaps fused with true RMS silence inside the word span
    intra_gaps: list[float] = []
    boundary_gaps: list[float] = []
    silences: list[SilenceInterval] = []
    seen_spans: set[tuple[int, int]] = set()

    for i in range(len(words) - 1):
        w_cur = words[i]
        w_nxt = words[i + 1]
        is_bound = _is_sentence_end(w_cur.word)
        raw_gap = max(0.0, w_nxt.start - w_cur.end)
        if is_bound:
            if 0.05 <= raw_gap <= 2.5:
                boundary_gaps.append(raw_gap)
        else:
            if 0.01 <= raw_gap <= 1.2:
                intra_gaps.append(raw_gap)

    # Use RMS silence intervals as primary ground-truth acoustic pauses (Whisper sometimes stretches word end over silence)
    for s0, s1 in rms_silences:
        if not _has_interior_overlap(s0, s1, rms_silences, duration_s):
            continue
        before, after = _find_nearest_words(s0, s1, words)
        if not before and not after:
            continue
        dur = round(s1 - s0, 3)
        is_bound = _is_sentence_end(before)
        key = (int(round(s0 * 10)), int(round(s1 * 10)))
        seen_spans.add(key)
        silences.append(
            SilenceInterval(
                start=s0,
                end=s1,
                duration=dur,
                is_boundary=is_bound,
                is_mid_clause_spike=False,
                before_word=before,
                after_word=after,
            )
        )
        if is_bound:
            boundary_gaps.append(dur)
        elif dur < 1.1:
            intra_gaps.append(dur)

    # Also capture any Whisper word gap >= 0.50s that wasn't already represented by RMS silence
    for i in range(len(words) - 1):
        w_cur = words[i]
        w_nxt = words[i + 1]
        gap = w_nxt.start - w_cur.end
        if gap < 0.50:
            continue
        mid = 0.5 * (w_cur.end + w_nxt.start)
        overlaps = any(s.start - 0.15 <= mid <= s.end + 0.15 for s in silences)
        if overlaps:
            continue
        silences.append(
            SilenceInterval(
                start=round(w_cur.end, 3),
                end=round(w_nxt.start, 3),
                duration=round(gap, 3),
                is_boundary=_is_sentence_end(w_cur.word),
                is_mid_clause_spike=False,
                before_word=w_cur.word,
                after_word=w_nxt.word,
            )
        )

    silences.sort(key=lambda s: s.start)

    baseline_pause = round(_trimmed_median(intra_gaps, default=0.18), 3)
    baseline_pause = max(0.08, min(0.55, baseline_pause))
    baseline_boundary = round(_trimmed_median(boundary_gaps, default=0.45), 3)
    baseline_boundary = max(0.25, min(1.10, baseline_boundary))

    # 2. Compute rolling local articulation/WPM curve (8-word window, syllable-safe baseline)
    wpm_raw_points: list[tuple[float, float]] = []
    win = min(8, max(3, len(words)))
    for i in range(len(words) - win + 1):
        w0 = words[i]
        w1 = words[i + win - 1]
        # Subtract normal sentence-boundary silences so finishing a sentence never looks like a slowdown
        boundary_sil = sum(
            s.duration for s in silences
            if s.is_boundary and s.start >= w0.start and s.end <= w1.end and s.duration < 1.2
        )
        span = max(0.6, (w1.end - w0.start) - boundary_sil)
        # Weight slightly by character length (~5 chars = 1 avg word) so long jargon words don't trigger false slowdowns
        avg_word_equiv = sum(max(2, min(11, len(_norm_tok(w.word)))) for w in words[i : i + win]) / 5.2
        local_wpm = (avg_word_equiv / span) * 60.0
        local_wpm = max(20.0, min(320.0, local_wpm))
        mid_t = 0.5 * (w0.start + w1.end)
        wpm_raw_points.append((round(mid_t, 3), local_wpm))

    # Global active speech span WPM anchored at trimmed median (not skewed upward)
    speech_span = max(1.0, words[-1].end - words[0].start)
    overall_wpm = (len(words) / speech_span) * 60.0
    if wpm_raw_points:
        baseline_wpm = round(max(55.0, min(250.0, _trimmed_median([p[1] for p in wpm_raw_points], default=overall_wpm))), 1)
    else:
        baseline_wpm = round(max(55.0, min(250.0, overall_wpm)), 1)

    wpm_curve: list[WpmPoint] = []
    disfluencies: list[DisfluencyEvent] = []

    for mid_t, wpm_val in wpm_raw_points:
        ratio = wpm_val / baseline_wpm if baseline_wpm > 0 else 1.0
        is_collapse = ratio <= wpm_collapse_ratio
        wpm_curve.append(
            WpmPoint(
                time_s=mid_t,
                wpm=round(wpm_val, 1),
                normalized_ratio=round(ratio, 3),
                is_collapse=is_collapse,
            )
        )

    # Collapse consecutive WPM collapse points into single events
    collapse_start: float | None = None
    collapse_end: float | None = None
    min_ratio = 1.0
    for pt in wpm_curve:
        if pt.is_collapse:
            if collapse_start is None:
                collapse_start = pt.time_s
                min_ratio = pt.normalized_ratio
            else:
                min_ratio = min(min_ratio, pt.normalized_ratio)
            collapse_end = pt.time_s
        elif collapse_start is not None:
            disfluencies.append(
                DisfluencyEvent(
                    kind="wpm_collapse",
                    start=round(max(0.0, collapse_start - 0.6), 3),
                    end=round(min(duration_s, (collapse_end or collapse_start) + 0.6), 3),
                    text=f"Local pace dropped to {int(min_ratio * 100)}% of baseline",
                    severity=round(min(2.0, (1.0 - min_ratio) * 2.5), 2),
                )
            )
            collapse_start = None
    if collapse_start is not None:
        disfluencies.append(
            DisfluencyEvent(
                kind="wpm_collapse",
                start=round(max(0.0, collapse_start - 0.6), 3),
                end=round(min(duration_s, (collapse_end or collapse_start) + 0.6), 3),
                text=f"Local pace dropped to {int(min_ratio * 100)}% of baseline",
                severity=round(min(2.0, (1.0 - min_ratio) * 2.5), 2),
            )
        )

    # 3. Classify silence intervals: natural breath pause vs mid-clause hesitation spike
    mid_thresh = max(mid_clause_abs_min, baseline_pause * mid_clause_mult)
    boundary_allow = max(1.05, baseline_boundary * BREATH_BOUNDARY_ALLOW_MULT)

    for s in silences:
        is_spike = False
        if s.is_boundary:
            # Allow normal sentence breathing (~0.35-0.95s); flag unusually long stalls (>= 1.42s or >= 2.2x breath baseline)
            if s.duration >= max(1.42, min(1.85, baseline_boundary * 2.15)):
                is_spike = True
        else:
            if s.duration >= mid_thresh or s.duration >= hard_stumble_pause:
                is_spike = True
        s.is_mid_clause_spike = is_spike
        if is_spike:
            disfluencies.append(
                DisfluencyEvent(
                    kind="pause_spike",
                    start=s.start,
                    end=s.end,
                    text=f"{s.duration:.2f}s mid-clause stall ({s.before_word} ... {s.after_word})".strip(),
                    severity=round(min(2.5, s.duration / max(mid_thresh, 0.5)), 2),
                )
            )

    # 4. Detect verbal fillers, self-repairs, and immediate word repetitions
    norm_tokens = [_norm_tok(w.word) for w in words]
    for i, tok in enumerate(norm_tokens):
        w = words[i]
        if tok in FILLER_WORDS:
            disfluencies.append(
                DisfluencyEvent(
                    kind="filler",
                    start=w.start,
                    end=w.end,
                    text=f'Filler "{w.word}"',
                    severity=0.8,
                )
            )
        if (
            i > 0
            and tok
            and len(tok) >= 2
            and tok == norm_tokens[i - 1]
            and (w.start - words[i - 1].end) <= 0.30
            and (w.probability < 0.85 or words[i - 1].probability < 0.85)
        ):
            disfluencies.append(
                DisfluencyEvent(
                    kind="repetition",
                    start=words[i - 1].start,
                    end=w.end,
                    text=f'Repeated word "{tok} {tok}"',
                    severity=1.0,
                )
            )
        for phrase in REPAIR_PHRASES:
            plen = len(phrase)
            if i + plen <= len(norm_tokens) and tuple(norm_tokens[i : i + plen]) == phrase:
                disfluencies.append(
                    DisfluencyEvent(
                        kind="self_repair",
                        start=w.start,
                        end=words[i + plen - 1].end,
                        text=f'Self-repair "{" ".join(phrase)}"',
                        severity=1.1,
                    )
                )
                break

    disfluencies.sort(key=lambda e: (e.start, -e.severity))

    return DSPProfile(
        duration_s=duration_s,
        word_count=len(words),
        noise_floor_rms=noise_floor,
        snr_db=snr_db,
        baseline_wpm=baseline_wpm,
        baseline_pause_s=baseline_pause,
        baseline_boundary_pause_s=baseline_boundary,
        silences=silences,
        disfluencies=disfluencies,
        wpm_curve=wpm_curve,
        waveform_peaks=waveform_peaks,
    )
