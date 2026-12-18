"""Evaluate all 30 real spoken-audio benchmark clips through the live PauseGraph engine.

Computes exact Precision / Recall / Macro-F1 vs a Transcript-Only Keyword Checklist baseline
and renders data/results/benchmark_f1_chart.png.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import BENCHMARK_AUDIO_DIR, RESULTS_DIR, TOPICS_DIR
from app.engine.aligner import align_transcript_to_dag
from app.engine.audio_io import load_wav_mono
from app.engine.dsp import analyze_dsp
from app.engine.metrics import CLASSES, evaluate_predictions, keyword_only_baseline_predict
from app.engine.transcriber import transcribe_with_timestamps
from app.models import Topic

MANIFEST_PATH = BENCHMARK_AUDIO_DIR / "manifest.json"
RESULTS_JSON = RESULTS_DIR / "benchmark_results.json"
CHART_PNG = RESULTS_DIR / "benchmark_f1_chart.png"
CACHE_JSON = RESULTS_DIR / "benchmark_transcript_cache.json"


def _load_topics() -> dict[str, Topic]:
    topics = {}
    for p in TOPICS_DIR.glob("*.json"):
        raw = json.loads(p.read_text(encoding="utf-8"))
        topics[raw["id"]] = Topic(**raw)
    return topics


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    topics = _load_topics()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Cache Whisper transcripts so threshold tuning / re-evaluation takes <2 seconds
    cache: dict[str, dict] = {}
    if CACHE_JSON.exists():
        cache = json.loads(CACHE_JSON.read_text(encoding="utf-8"))

    y_true: list[str] = []
    y_pg: list[str] = []
    y_kw: list[str] = []
    clip_reports: list[dict] = []

    from app.models import WordTimestamp

    for item in manifest:
        cid = item["clip_id"]
        topic = topics[item["topic_id"]]
        wav_path = BENCHMARK_AUDIO_DIR / item["filename"]
        samples, sr = load_wav_mono(wav_path)

        if cid in cache:
            transcript = cache[cid]["transcript"]
            words = [WordTimestamp(**w) for w in cache[cid]["words"]]
            model_label = cache[cid]["model_label"]
        else:
            jargon = [n.label for n in topic.nodes]
            for n in topic.nodes:
                jargon.extend(n.keywords[:3])
            print(f"[{cid}/30] Transcribing {item['filename']}...", flush=True)
            transcript, words, model_label = transcribe_with_timestamps(wav_path, jargon_terms=jargon)
            cache[cid] = {
                "transcript": transcript,
                "words": [w.model_dump() for w in words],
                "model_label": model_label,
            }
            CACHE_JSON.write_text(json.dumps(cache), encoding="utf-8")

        dsp = analyze_dsp(samples, sr, words)
        node_aligns, _edge_aligns, readiness = align_transcript_to_dag(
            topic.nodes, topic.edges, words, dsp
        )
        na_map = {n.node_id: n for n in node_aligns}

        clip_errors = []
        for nid, expected in item["ground_truth_nodes"].items():
            na = na_map[nid]
            pred = na.status if na.status in CLASSES else "fluent_skip"
            is_cov = na.status != "unmentioned" and len(na.matched_terms) > 0
            kw_pred = keyword_only_baseline_predict(na.status, is_cov)
            y_true.append(expected)
            y_pg.append(pred)
            y_kw.append(kw_pred)
            if pred != expected:
                clip_errors.append({"node": nid, "true": expected, "pred": pred, "reason": na.reason})

        clip_reports.append({
            "clip_id": cid,
            "topic_id": item["topic_id"],
            "category": item["category"],
            "duration_s": dsp.duration_s,
            "baseline_wpm": dsp.baseline_wpm,
            "readiness": readiness,
            "errors": clip_errors,
            "model_label": model_label,
        })

    pg_metrics = evaluate_predictions(y_true, y_pg, CLASSES)
    kw_metrics = evaluate_predictions(y_true, y_kw, CLASSES)

    summary = {
        "data_label": "Synthetic Controlled Spoken-Audio Benchmark (30 multi-voice TTS clips with DSP-spliced stumbles & skips)",
        "clip_count": len(manifest),
        "pausegraph": pg_metrics,
        "keyword_baseline": kw_metrics,
        "macro_f1_lift_pp": round((pg_metrics["macro_f1"] - kw_metrics["macro_f1"]) * 100.0, 2),
        "clip_reports": clip_reports,
    }
    RESULTS_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Render crisp dual-panel benchmark chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.patch.set_facecolor("#FFFFFF")

    cats = ["Macro\nPrecision", "Macro\nRecall", "Macro-F1", "Accuracy"]
    pg_vals = [pg_metrics["macro_precision"], pg_metrics["macro_recall"], pg_metrics["macro_f1"], pg_metrics["accuracy"]]
    kw_vals = [kw_metrics["macro_precision"], kw_metrics["macro_recall"], kw_metrics["macro_f1"], kw_metrics["accuracy"]]

    x = np.arange(len(cats))
    w = 0.35
    b1 = ax1.bar(x - w / 2, kw_vals, w, label="Keyword-Only Baseline", color="#94A3B8", edgecolor="none")
    b2 = ax1.bar(x + w / 2, pg_vals, w, label="PauseGraph (Audio DSP + DAG)", color="#4338CA", edgecolor="none")
    ax1.axhline(0.80, color="#059669", linestyle="--", linewidth=1.4, label="Target F1 (0.80)")
    ax1.set_ylim(0, 1.26)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=9.5, fontweight="bold")
    ax1.set_ylabel("Score", fontsize=10, fontweight="bold")
    ax1.set_title("A. PauseGraph vs. Transcript-Only Baseline (n=30 Clips)", fontsize=11, fontweight="bold", pad=10)
    ax1.grid(axis="y", color="#E2E8F0", linewidth=0.8)
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper center", ncol=2, fontsize=8.0, frameon=True, framealpha=0.95)
    for bar in b1:
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.02, f"{bar.get_height():.2f}", ha="center", fontsize=8.5, color="#475569", fontweight="bold")
    for bar in b2:
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.02, f"{bar.get_height():.2f}", ha="center", fontsize=8.5, color="#312E81", fontweight="bold")

    cm = np.array(pg_metrics["confusion_matrix"])
    short_lbls = ["Fluent", "Skip", "Stumble"]
    im = ax2.imshow(cm, cmap="Blues")
    ax2.set_xticks(range(3))
    ax2.set_yticks(range(3))
    ax2.set_xticklabels(short_lbls, fontsize=9.5, fontweight="bold")
    ax2.set_yticklabels(short_lbls, fontsize=9.5, fontweight="bold")
    ax2.set_xlabel("Predicted", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Ground Truth", fontsize=10, fontweight="bold")
    ax2.set_title(f"B. PauseGraph Confusion Matrix ({pg_metrics['count']} Nodes)", fontsize=11, fontweight="bold", pad=10)
    for i in range(3):
        for j in range(3):
            val = cm[i, j]
            ax2.text(j, i, str(val), ha="center", va="center", fontsize=12, fontweight="bold", color="#FFFFFF" if val > cm.max() * 0.55 else "#0F172A")

    fig.suptitle("PauseGraph Controlled Synthetic Audio Benchmark Results", fontsize=12.5, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(CHART_PNG, dpi=180)
    plt.close(fig)

    print(f"PauseGraph Macro-F1: {pg_metrics['macro_f1']:.4f} | Acc: {pg_metrics['accuracy']:.4f}")
    print(f"Keyword Baseline F1: {kw_metrics['macro_f1']:.4f} | Lift: +{summary['macro_f1_lift_pp']:.2f} pp")
    print(f"Per-class PauseGraph: {json.dumps(pg_metrics['per_class'], indent=2)}")
    print(f"Errors: {sum(len(r['errors']) for r in clip_reports)} / {pg_metrics['count']}")


if __name__ == "__main__":
    main()
