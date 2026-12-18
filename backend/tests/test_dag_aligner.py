from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.aligner import align_transcript_to_dag
from app.engine.dag_builder import build_dag_deterministic, validate_dag
from app.models import CausalEdge, ConceptNode, DSPProfile, DisfluencyEvent, SilenceInterval, WordTimestamp


def _mini_dag():
    nodes = [
        ConceptNode(id="a", label="Disk Pages", keywords=["disk", "pages", "seek"]),
        ConceptNode(id="b", label="Internal Nodes", keywords=["internal", "separator", "fanout"]),
        ConceptNode(id="c", label="Linked Leaves", keywords=["linked", "neighbor", "chain"]),
        ConceptNode(id="d", label="Range Scan", keywords=["range", "between", "scan"]),
    ]
    edges = [
        CausalEdge(source="a", target="b", mechanism_label="pack keys", mechanism_keywords=["separator", "fanout"]),
        CausalEdge(source="b", target="c", mechanism_label="store at leaf", mechanism_keywords=["leaf", "linked"]),
        CausalEdge(source="c", target="d", mechanism_label="walk sequentially", mechanism_keywords=["sequential", "scan"]),
    ]
    return nodes, edges


def _words(sentence: str, start: float = 0.2, step: float = 0.35) -> list[WordTimestamp]:
    out = []
    t = start
    for tok in sentence.split():
        out.append(WordTimestamp(word=tok, start=round(t, 3), end=round(t + 0.25, 3)))
        t += step
    return out


def test_validate_dag_removes_cycles():
    nodes = [ConceptNode(id="x", label="X"), ConceptNode(id="y", label="Y")]
    edges = [CausalEdge(source="x", target="y"), CausalEdge(source="y", target="x")]
    vn, ve = validate_dag(nodes, edges)
    assert len(vn) == 2
    assert len(ve) == 1
    assert vn[0].level == 0 and vn[1].level == 1


def test_deterministic_dag_builder_produces_valid_graph():
    notes = (
        "Databases store rows on disk pages because seeks are slow. "
        "Therefore internal nodes hold separator keys only to boost fanout. "
        "Because leaves sit at equal depth lookups stay balanced. "
        "Finally leaves form a linked list so range queries scan sequentially."
    )
    nodes, edges = build_dag_deterministic("B+ Trees", notes)
    assert 3 <= len(nodes) <= 8
    assert len(edges) == len(nodes) - 1


def test_aligner_marks_fluent_skip_and_acoustic_stumble():
    nodes, edges = _mini_dag()
    # Mentions A (stumble!), skips B cleanly (no internal/separator), mentions C and D smoothly with sequential scan
    words = _words(
        "Disk pages have slow seek overhead. "
        "Then linked neighbor chain lets us run range queries between values with sequential scan."
    )
    dsp = DSPProfile(
        duration_s=words[-1].end + 0.5,
        word_count=len(words),
        noise_floor_rms=0.001,
        snr_db=35.0,
        baseline_wpm=160.0,
        baseline_pause_s=0.12,
        baseline_boundary_pause_s=0.45,
        silences=[SilenceInterval(start=0.55, end=1.95, duration=1.4, is_boundary=False, is_mid_clause_spike=True)],
        disfluencies=[DisfluencyEvent(kind="pause_spike", start=0.55, end=1.95, text="1.40s stall", severity=2.0)],
    )
    na, ea, score = align_transcript_to_dag(nodes, edges, words, dsp)
    by_id = {n.node_id: n for n in na}
    assert by_id["a"].status == "acoustic_stumble"
    assert by_id["a"].clip_start_s is not None and by_id["a"].clip_end_s is not None
    assert 0.6 <= (by_id["a"].clip_end_s - by_id["a"].clip_start_s) <= 3.5
    assert by_id["b"].status == "fluent_skip"
    assert by_id["d"].status == "fluent_covered"
    assert 0.0 < score < 100.0
