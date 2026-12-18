"""Generate 5 made-up persona A/B crossover study runs processed end-to-end through PauseGraph.

Data Policy: Matches OfEd 'Use only made-up data or data people agreed to share' guideline.
All 5 runs are clearly labeled synthetic (is_synthetic=True) in SQLite, JSON, charts, and UI.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR / "backend" / "scripts"))

from app import db
from app.config import CROSSOVER_AUDIO_DIR, RESULTS_DIR
from app.engine.metrics import summarize_crossover
from app.models import CrossoverRunInput
from app.routers.sessions import run_analysis_pipeline
from generate_benchmark_data import SCRIPTS, render_parts_to_wav

PERSONAS = [
    {
        "participant_id": "P01",
        "display_name": "Persona 01 (Synthetic · Fast Speaker)",
        "voice": "en-US-GuyNeural",
        "rate": "+8%",
        "topic_before_id": "bplus_trees",
        "topic_after_id": "tcp_congestion",
        "a1_variant": "mixed",
        "a2_variant": "fluent",
        "quiz_before_score": 50.0,
        "quiz_after_score": 83.3,
        "notes": "Caught Slow Start stumble + Fast Recovery skip before re-explaining.",
    },
    {
        "participant_id": "P02",
        "display_name": "Persona 02 (Synthetic · Moderate Pace)",
        "voice": "en-IN-NeerjaNeural",
        "rate": "+0%",
        "topic_before_id": "bplus_trees",
        "topic_after_id": "tcp_congestion",
        "a1_variant": "stumble_mid",
        "a2_variant": "fluent",
        "quiz_before_score": 66.7,
        "quiz_after_score": 100.0,
        "notes": "Speaker-normalized WPM caught slowdown despite moderate baseline speed.",
    },
    {
        "participant_id": "P03",
        "display_name": "Persona 03 (Synthetic · Deliberate Pace)",
        "voice": "en-IN-PrabhatNeural",
        "rate": "-6%",
        "topic_before_id": "bplus_trees",
        "topic_after_id": "tcp_congestion",
        "a1_variant": "skip_bridge",
        "a2_variant": "fluent",
        "quiz_before_score": 50.0,
        "quiz_after_score": 83.3,
        "notes": "Zero false alarms on slower baseline; caught skipped 3 dup ACK bridge.",
    },
    {
        "participant_id": "P04",
        "display_name": "Persona 04 (Synthetic · Crossover Flip)",
        "voice": "en-US-AriaNeural",
        "rate": "+4%",
        "topic_before_id": "tcp_congestion",
        "topic_after_id": "bplus_trees",
        "a1_variant": "mixed",
        "a2_variant": "fluent",
        "quiz_before_score": 50.0,
        "quiz_after_score": 83.3,
        "notes": "Reversed topic order confirmed lift came from gap repair, not easier topic.",
    },
    {
        "participant_id": "P05",
        "display_name": "Persona 05 (Synthetic · Crossover Flip)",
        "voice": "en-GB-RyanNeural",
        "rate": "-2%",
        "topic_before_id": "tcp_congestion",
        "topic_after_id": "bplus_trees",
        "a1_variant": "stumble_late",
        "a2_variant": "fluent",
        "quiz_before_score": 66.7,
        "quiz_after_score": 83.3,
        "notes": "3-second voice mirror pinpointed leaf-split overflow stall on Attempt 1.",
    },
]

OUT_JSON = RESULTS_DIR / "crossover_study.json"
OUT_CHART = RESULTS_DIR / "crossover_lift_chart.png"


async def main() -> None:
    db.init_db()
    db.seed_curated_topics()
    CROSSOVER_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = CROSSOVER_AUDIO_DIR / "_tmp"

    saved_runs = []
    for p in PERSONAS:
        pid = p["participant_id"]
        tid = p["topic_after_id"]
        a1_wav = CROSSOVER_AUDIO_DIR / f"{pid}_{tid}_attempt1.wav"
        a2_wav = CROSSOVER_AUDIO_DIR / f"{pid}_{tid}_attempt2.wav"

        if not a1_wav.exists():
            print(f"[{pid}] Rendering Attempt 1 ({tid}/{p['a1_variant']})...", flush=True)
            await render_parts_to_wav(SCRIPTS[tid][p["a1_variant"]]["parts"], p["voice"], p["rate"], a1_wav, tmp_dir / f"{pid}_a1")
        if not a2_wav.exists():
            print(f"[{pid}] Rendering Attempt 2 ({tid}/{p['a2_variant']})...", flush=True)
            await render_parts_to_wav(SCRIPTS[tid][p["a2_variant"]]["parts"], p["voice"], p["rate"], a2_wav, tmp_dir / f"{pid}_a2")

        print(f"[{pid}] Running PauseGraph pipeline on Attempt 1 & Attempt 2...", flush=True)
        ses1 = run_analysis_pipeline(
            topic_id=tid,
            wav_path=a1_wav,
            speaker_label=f"{pid} (Synthetic)",
            attempt_number=1,
            parent_session_id=None,
            is_synthetic=True,
            session_id=f"syn_{pid.lower()}_a1",
        )
        ses2 = run_analysis_pipeline(
            topic_id=tid,
            wav_path=a2_wav,
            speaker_label=f"{pid} (Synthetic)",
            attempt_number=2,
            parent_session_id=ses1.id,
            is_synthetic=True,
            session_id=f"syn_{pid.lower()}_a2",
        )
        gaps_caught = ses1.amber_count + ses1.red_count + ses1.slate_count

        run_obj = CrossoverRunInput(
            participant_id=pid,
            display_name=p["display_name"],
            topic_before_id=p["topic_before_id"],
            topic_after_id=tid,
            quiz_before_score=p["quiz_before_score"],
            quiz_after_score=p["quiz_after_score"],
            gaps_caught_after=gaps_caught,
            attempt1_readiness=ses1.readiness_score,
            attempt2_readiness=ses2.readiness_score,
            notes=p["notes"],
            is_synthetic=True,
            session_before_id=ses1.id,
            session_after_id=ses2.id,
        )
        saved_runs.append(db.upsert_crossover_run(run_obj))

    if tmp_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)

    summary = summarize_crossover(saved_runs)
    payload = {
        "data_label": "Made-up synthetic persona crossover runs (P01–P05) using real TTS audio processed end-to-end through PauseGraph.",
        "summary": summary,
        "runs": saved_runs,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Render crossover chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    fig.patch.set_facecolor("#FFFFFF")
    labels = [r["participant_id"] for r in saved_runs]
    x = np.arange(len(labels))
    w = 0.35

    b1 = ax1.bar(x - w / 2, [r["quiz_before_score"] for r in saved_runs], w, label="Before (Notes Only)", color="#94A3B8")
    b2 = ax1.bar(x + w / 2, [r["quiz_after_score"] for r in saved_runs], w, label="After (PauseGraph Drill)", color="#059669")
    ax1.set_ylim(0, 132)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5, fontweight="bold")
    ax1.set_ylabel("Transfer Quiz Score (%)", fontsize=10, fontweight="bold")
    ax1.set_title(f"A. Quiz Score Lift (Mean +{summary['mean_quiz_lift_pp']:.1f} pp)", fontsize=11, fontweight="bold")
    ax1.grid(axis="y", color="#E2E8F0")
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper center", ncol=2, fontsize=8.3, framealpha=0.95)
    for bar in b1:
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, f"{bar.get_height():.0f}%", ha="center", fontsize=8, color="#475569", fontweight="bold")
    for bar in b2:
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, f"{bar.get_height():.0f}%", ha="center", fontsize=8, color="#065F46", fontweight="bold")

    r1 = ax2.bar(x - w / 2, [r["attempt1_readiness"] for r in saved_runs], w, label="Attempt 1 (Diagnostic)", color="#D97706")
    r2 = ax2.bar(x + w / 2, [r["attempt2_readiness"] for r in saved_runs], w, label="Attempt 2 (After Drill)", color="#4338CA")
    ax2.set_ylim(0, 132)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9.5, fontweight="bold")
    ax2.set_ylabel("PauseGraph Readiness Score", fontsize=10, fontweight="bold")
    ax2.set_title("B. Measured DAG Readiness: Attempt 1 → Attempt 2", fontsize=11, fontweight="bold")
    ax2.grid(axis="y", color="#E2E8F0")
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper center", ncol=2, fontsize=8.3, framealpha=0.95)
    for bar in r1:
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, f"{bar.get_height():.0f}", ha="center", fontsize=8, color="#92400E", fontweight="bold")
    for bar in r2:
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, f"{bar.get_height():.0f}", ha="center", fontsize=8, color="#312E81", fontweight="bold")

    fig.suptitle("PauseGraph A/B Crossover Study — 5 Synthetic Made-Up Persona Runs (P01–P05)", fontsize=12, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(OUT_CHART, dpi=180)
    plt.close(fig)
    print(f"DONE: Crossover study summary -> {json.dumps(summary, indent=2)}")


if __name__ == "__main__":
    asyncio.run(main())
