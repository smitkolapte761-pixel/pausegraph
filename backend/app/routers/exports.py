from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from app import db
from app.config import RESULTS_DIR

router = APIRouter(prefix="/api/exports", tags=["exports"])

DEMO_VIDEO_PATH = RESULTS_DIR / "pausegraph_demo_2min.mp4"


def _session_to_markdown(sid: str) -> str:
    rec = db.get_session(sid)
    if not rec:
        raise HTTPException(status_code=404, detail="Session not found")
    a = rec[0]
    lines = [
        f"# PauseGraph Readiness Report — {a.topic_title}",
        "",
        f"- **Session ID:** `{a.id}` (Attempt #{a.attempt_number})",
        f"- **Speaker:** {a.speaker_label}" + (" *(synthetic fixture)*" if a.is_synthetic else ""),
        f"- **Readiness Score:** **{a.readiness_score:.1f} / 100**",
        f"- **Duration:** {a.duration_s:.1f}s | **Baseline WPM:** {a.dsp.baseline_wpm:.1f} | **Baseline Pause:** {a.dsp.baseline_pause_s:.2f}s",
        f"- **Counts:** {a.green_count} Green (Fluent) · {a.amber_count} Amber (Fluent Skip) · {a.red_count} Red (Acoustic Stumble) · {a.slate_count} Slate (Unmentioned)",
        f"- **Transcriber:** `{a.whisper_model}`",
        "",
        "## Concept Node Breakdown",
        "",
        "| Node | Status | Local WPM | Max Pause (s) | Diagnosis |",
        "| :--- | :--- | :---: | :---: | :--- |",
    ]
    for n in a.node_alignments:
        wpm_s = f"{n.local_wpm:.0f}" if n.local_wpm else "-"
        lines.append(f"| {n.label} | `{n.status}` | {wpm_s} | {n.max_pause_s:.2f} | {n.reason} |")
    lines.extend(["", "## Causal Bridge Audit", ""])
    for e in a.edge_alignments:
        lines.append(f"- `{e.source} -> {e.target}` (**{e.status}**): {e.reason}")
    lines.extend(["", "## Transcript", "", a.transcript, ""])
    return "\n".join(lines)


@router.get("/session/{session_id}/markdown")
def export_session_md(session_id: str):
    md = _session_to_markdown(session_id)
    return PlainTextResponse(
        md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="pausegraph_{session_id}.md"'},
    )


@router.get("/session/{session_id}/json")
def export_session_json(session_id: str):
    rec = db.get_session(session_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Session not found")
    return rec[0].model_dump()


@router.get("/demo-video")
def get_demo_video():
    if not DEMO_VIDEO_PATH.exists():
        raise HTTPException(status_code=404, detail="Demo video not generated yet")
    return FileResponse(DEMO_VIDEO_PATH, media_type="video/mp4", headers={"Accept-Ranges": "bytes"})


@router.get("/overview")
def get_export_overview() -> dict:
    bench_path = RESULTS_DIR / "benchmark_results.json"
    cross_path = RESULTS_DIR / "crossover_study.json"
    return {
        "demo_video_available": DEMO_VIDEO_PATH.exists(),
        "demo_video_url": "/api/exports/demo-video",
        "demo_video_size_mb": round(DEMO_VIDEO_PATH.stat().st_size / (1024 * 1024), 2) if DEMO_VIDEO_PATH.exists() else 0,
        "benchmark_available": bench_path.exists(),
        "benchmark_summary": json.loads(bench_path.read_text(encoding="utf-8")).get("pausegraph") if bench_path.exists() else None,
        "crossover_available": cross_path.exists(),
        "session_count": len(db.list_sessions(limit=200)),
        "topic_count": len(db.list_topics()),
    }
