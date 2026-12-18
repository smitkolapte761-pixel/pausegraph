from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.diff_engine import compute_session_diff
from app.engine.metrics import evaluate_predictions, summarize_crossover
from app.models import DSPProfile, NodeAlignment, SessionAnalysis


def _dummy_session(sid: str, statuses: dict[str, str], readiness: float) -> SessionAnalysis:
    nodes = [
        NodeAlignment(node_id=k, label=k.title(), status=v, max_pause_s=1.2 if v == "acoustic_stumble" else 0.2)
        for k, v in statuses.items()
    ]
    return SessionAnalysis(
        id=sid,
        topic_id="t1",
        topic_title="Topic 1",
        duration_s=30.0,
        readiness_score=readiness,
        green_count=sum(1 for v in statuses.values() if v == "fluent_covered"),
        amber_count=sum(1 for v in statuses.values() if v == "fluent_skip"),
        red_count=sum(1 for v in statuses.values() if v == "acoustic_stumble"),
        slate_count=0,
        created_at="2026-12-19T00:00:00Z",
        transcript="test",
        words=[],
        dsp=DSPProfile(
            duration_s=30.0,
            word_count=10,
            noise_floor_rms=0.0,
            snr_db=40.0,
            baseline_wpm=140.0,
            baseline_pause_s=0.15,
            baseline_boundary_pause_s=0.4,
        ),
        node_alignments=nodes,
        edge_alignments=[],
        audio_url=f"/api/sessions/{sid}/audio",
    )


def test_session_diff_tracks_resolved_gaps():
    b = _dummy_session("s1", {"a": "acoustic_stumble", "b": "fluent_skip", "c": "fluent_covered"}, 58.3)
    a = _dummy_session("s2", {"a": "fluent_covered", "b": "fluent_covered", "c": "fluent_covered"}, 100.0)
    diff = compute_session_diff(b, a)
    assert diff.resolved_gaps == 2
    assert diff.remaining_gaps == 0
    assert diff.readiness_delta == 41.7


def test_evaluate_predictions_perfect_vs_keyword_baseline():
    y_true = ["fluent_covered", "fluent_skip", "acoustic_stumble"] * 5
    res_good = evaluate_predictions(y_true, y_true)
    # Keyword baseline can never emit acoustic_stumble
    y_kw = ["fluent_covered" if y != "fluent_skip" else "fluent_skip" for y in y_true]
    res_kw = evaluate_predictions(y_true, y_kw)
    assert res_good["macro_f1"] == 1.0
    assert res_kw["macro_f1"] < 0.70


def test_summarize_crossover():
    runs = [
        {"quiz_before_score": 50, "quiz_after_score": 83.3, "gaps_caught_after": 2, "attempt1_readiness": 55, "attempt2_readiness": 90, "is_synthetic": True},
        {"quiz_before_score": 66.7, "quiz_after_score": 100, "gaps_caught_after": 3, "attempt1_readiness": 60, "attempt2_readiness": 95, "is_synthetic": True},
    ]
    s = summarize_crossover(runs)
    assert s["count"] == 2
    assert s["mean_quiz_lift_pp"] == 33.3
    assert s["synthetic_count"] == 2
