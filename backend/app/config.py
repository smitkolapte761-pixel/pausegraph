from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
TOPICS_DIR = DATA_DIR / "topics"
AUDIO_DIR = DATA_DIR / "audio"
UPLOADS_DIR = AUDIO_DIR / "uploads"
CLIPS_DIR = AUDIO_DIR / "clips"
BENCHMARK_AUDIO_DIR = AUDIO_DIR / "benchmark"
CROSSOVER_AUDIO_DIR = AUDIO_DIR / "crossover"
RESULTS_DIR = DATA_DIR / "results"
DB_PATH = DATA_DIR / "pausegraph.db"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"

for d in (
    TOPICS_DIR,
    UPLOADS_DIR,
    CLIPS_DIR,
    BENCHMARK_AUDIO_DIR,
    CROSSOVER_AUDIO_DIR,
    RESULTS_DIR,
):
    d.mkdir(parents=True, exist_ok=True)

WHISPER_MODEL = os.getenv("PAUSEGRAPH_WHISPER_MODEL", "base.en")
WHISPER_DEVICE = os.getenv("PAUSEGRAPH_WHISPER_DEVICE", "auto")  # auto | cpu | cuda

OPENCODE_MODELS_URL = "https://opencode.ai/zen/v1/models"
OPENCODE_DEFAULT_MODEL = os.getenv(
    "PAUSEGRAPH_OPENCODE_MODEL", "opencode/deepseek-v4.1-flash-free"
)
OPENCODE_FALLBACK_CHAIN = [
    "opencode/deepseek-v4.1-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/big-pickle",
]
OPENCODE_TIMEOUT_SECONDS = int(os.getenv("PAUSEGRAPH_OPENCODE_TIMEOUT", "45"))
OPENCODE_ENABLED = os.getenv("PAUSEGRAPH_OPENCODE_ENABLED", "1") != "0"

# DSP thresholds (speaker-normalized; tuned on controlled 30-clip benchmark)
MIN_AUDIO_SECONDS = 8.0
MIN_WORDS_FOR_BASELINE = 10
RMS_FRAME_MS = 25
MIN_SILENCE_S = 0.30
BREATH_BOUNDARY_ALLOW_MULT = 1.45
MID_CLAUSE_PAUSE_MULT = 1.85
MID_CLAUSE_PAUSE_ABS_MIN_S = 0.65
HARD_STUMBLE_PAUSE_S = 1.25
WPM_WINDOW_WORDS = 5
WPM_COLLAPSE_RATIO = 0.68
NODE_COVERAGE_THRESHOLD = 0.34
EDGE_MECHANISM_THRESHOLD = 0.34
