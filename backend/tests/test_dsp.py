from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.dsp import analyze_dsp
from app.models import WordTimestamp


def _make_wave_with_silences(total_s: float, silences: list[tuple[float, float]], sr: int = 16000, noise_amp: float = 0.0) -> np.ndarray:
    t = np.linspace(0, total_s, int(total_s * sr), endpoint=False)
    sig = 0.25 * np.sin(2 * np.pi * 220 * t).astype(np.float32)
    for s0, s1 in silences:
        sig[int(s0 * sr) : int(s1 * sr)] = 0.0
    if noise_amp > 0:
        rng = np.random.default_rng(42)
        sig += rng.normal(0.0, noise_amp, size=sig.shape).astype(np.float32)
    return sig


def test_empty_words_handled_gracefully():
    samples = np.zeros(16000 * 2, dtype=np.float32)
    dsp = analyze_dsp(samples, 16000, [])
    assert dsp.word_count == 0
    assert dsp.baseline_wpm == 0.0


def test_distinguishes_breath_boundary_from_mid_clause_stall():
    words: list[WordTimestamp] = []
    t = 0.3
    sentence1 = ["Relational", "databases", "store", "rows", "on", "disk", "pages", "for", "durability."]
    for w in sentence1:
        words.append(WordTimestamp(word=w, start=round(t, 3), end=round(t + 0.28, 3)))
        t += 0.42
    # Normal sentence-end breathing pause: 0.75s
    t += 0.75
    sentence2_a = ["Each", "internal", "node", "holds"]
    for w in sentence2_a:
        words.append(WordTimestamp(word=w, start=round(t, 3), end=round(t + 0.28, 3)))
        t += 0.42
    # Huge mid-clause stall: 1.55s
    stall_start = t - 0.14
    t += 1.55
    stall_end = t
    sentence2_b = ["uh", "separator", "keys", "and", "pointers", "only."]
    for w in sentence2_b:
        words.append(WordTimestamp(word=w, start=round(t, 3), end=round(t + 0.28, 3)))
        t += 0.42

    total_s = t + 0.5
    samples = _make_wave_with_silences(total_s, [(4.08, 4.83), (stall_start, stall_end)])
    dsp = analyze_dsp(samples, 16000, words)

    spikes = [s for s in dsp.silences if s.is_mid_clause_spike]
    assert len(spikes) >= 1
    assert any(abs(s.start - stall_start) < 0.35 and s.duration >= 1.2 for s in spikes)
    assert any(e.kind == "filler" for e in dsp.disfluencies)


def test_fan_noise_does_not_hide_long_mid_clause_pause():
    words = [
        WordTimestamp(word="We", start=0.2, end=0.5),
        WordTimestamp(word="send", start=0.6, end=0.9),
        WordTimestamp(word="packets", start=1.0, end=1.4),
        WordTimestamp(word="via", start=1.5, end=1.7),
        WordTimestamp(word="router", start=1.8, end=2.2),
        WordTimestamp(word="queues", start=3.9, end=4.3),
        WordTimestamp(word="efficiently.", start=4.4, end=4.9),
    ]
    samples = _make_wave_with_silences(5.5, [(2.25, 3.85)], noise_amp=0.01)
    dsp = analyze_dsp(samples, 16000, words)
    assert any(s.is_mid_clause_spike and s.duration >= 1.2 for s in dsp.silences)


def test_speaker_baseline_scales_for_slow_vs_fast_speakers():
    def build_words(step: float) -> list[WordTimestamp]:
        toks = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
        out = []
        t = 0.2
        for tok in toks:
            out.append(WordTimestamp(word=tok, start=round(t, 3), end=round(t + step * 0.65, 3)))
            t += step
        return out

    fast = analyze_dsp(_make_wave_with_silences(5.0, []), 16000, build_words(0.32))
    slow = analyze_dsp(_make_wave_with_silences(9.0, []), 16000, build_words(0.62))
    assert fast.baseline_wpm > slow.baseline_wpm * 1.6
