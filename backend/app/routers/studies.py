from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app import db
from app.config import RESULTS_DIR
from app.engine.metrics import summarize_crossover
from app.models import CrossoverRunInput

router = APIRouter(prefix="/api/studies", tags=["studies"])

CHART_PATH = RESULTS_DIR / "crossover_lift_chart.png"
META_PATH = RESULTS_DIR / "crossover_study.json"


@router.get("")
def get_crossover_study() -> dict:
    runs = db.list_crossover_runs()
    summary = summarize_crossover(runs)
    meta = json.loads(META_PATH.read_text(encoding="utf-8")) if META_PATH.exists() else {}
    return {
        "data_label": (
            "Made-up synthetic persona audio runs (P01–P05, processed end-to-end through PauseGraph) "
            "per OfEd 'Use only made-up data' policy — live human runs can also be logged here."
        ),
        "summary": summary,
        "runs": runs,
        "meta": meta,
        "chart_available": CHART_PATH.exists(),
    }


@router.post("/runs")
def add_crossover_run(item: CrossoverRunInput) -> dict:
    saved = db.upsert_crossover_run(item)
    return {"saved": True, "run": saved, "summary": summarize_crossover(db.list_crossover_runs())}


@router.get("/chart")
def get_crossover_chart():
    if not CHART_PATH.exists():
        raise HTTPException(status_code=404, detail="Crossover chart not generated yet")
    return FileResponse(CHART_PATH, media_type="image/png")
