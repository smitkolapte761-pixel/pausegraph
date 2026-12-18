from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.config import BENCHMARK_AUDIO_DIR, RESULTS_DIR

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])

MANIFEST_PATH = BENCHMARK_AUDIO_DIR / "manifest.json"
SUMMARY_PATH = RESULTS_DIR / "benchmark_results.json"
CHART_PATH = RESULTS_DIR / "benchmark_f1_chart.png"


@router.get("")
def get_benchmark_summary() -> dict:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) if MANIFEST_PATH.exists() else []
    results = json.loads(SUMMARY_PATH.read_text(encoding="utf-8")) if SUMMARY_PATH.exists() else None
    return {
        "data_label": "Synthetic Controlled Spoken-Audio Benchmark (multi-voice TTS + spliced acoustic stumbles & omitted causal links)",
        "clip_count": len(manifest),
        "manifest": manifest,
        "results": results,
        "chart_available": CHART_PATH.exists(),
    }


@router.get("/chart")
def get_benchmark_chart():
    if not CHART_PATH.exists():
        raise HTTPException(status_code=404, detail="Benchmark chart not generated yet")
    return FileResponse(CHART_PATH, media_type="image/png")


@router.get("/audio/{filename}")
def get_benchmark_audio(filename: str):
    safe = Path(filename).name
    target = BENCHMARK_AUDIO_DIR / safe
    if not target.exists():
        raise HTTPException(status_code=404, detail="Benchmark audio not found")
    return FileResponse(target, media_type="audio/wav", headers={"Accept-Ranges": "bytes"})
