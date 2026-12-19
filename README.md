# PauseGraph v1.0

**Vocal-Hesitation and Causal-Skip X-Ray for Live Explanations**

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18%20%2B%20TypeScript-20232A?style=flat-square&logo=react&logoColor=61DAFB)](https://react.dev/)
[![Tests](https://img.shields.io/badge/pytest-17%2F17%20Passing-10b981?style=flat-square)](#running-tests)
[![Demo](https://img.shields.io/badge/Demo%20Video-2%20min%20MP4-0ea5e9?style=flat-square)](data/results/pausegraph_demo_2min.mp4)

<div align="center">
  <img src="docs/screenshots/pausegraph_demo.gif" alt="PauseGraph v1.0 Live App Walkthrough" width="880" />
</div>

### Key UI Previews
| Causal DAG X-Ray & 3s Voice Mirror | Benchmark Lab (`0.8647` Macro-F1) | Attempt 1 vs. Attempt 2 Diff |
|---|---|---|
| ![X-Ray View](docs/screenshots/02_studio_xray_red_amber.png) | ![Benchmark Lab](docs/screenshots/04_benchmark_lab.png) | ![Diff View](docs/screenshots/03_studio_diff_view.png) |

---

PauseGraph aligns millisecond vocal hesitation physics (speaker-normalized mid-clause pause spikes, rolling WPM collapse, fillers, and self-repairs) directly onto a causal concept dependency DAG built from your study notes.

Unlike global speech coaches (which only count `"um"` and average WPM) or text-only AI tutors (which ignore how your voice hesitated), PauseGraph exposes **two invisible comprehension failure modes side-by-side**:

- **Acoustic Stumble (`Red`):** You named the concept, but your voice paused mid-clause (`>= 1.85x` personal baseline or `>= 1.25s`), slowed sharply (`<= 68%` baseline WPM), or self-repaired right around that term.
- **Fluent Hand-Wave / Causal Skip (`Amber`):** You spoke smoothly at full speed, but skipped an interior concept or omitted the connecting causal bridge mechanism between two concepts.
- **Fluent & Covered (`Green`):** Concept and incoming bridge articulated smoothly at normal personal pace.
- **3-Second Voice Mirror:** Clicking any flagged node plays the exact sliced `~3.2s` audio clip of your own hesitation and provides a targeted 30-second micro-repair drill + Attempt 1 vs. Attempt 2 readiness diff.

---

## Zero-API-Key Architecture (OpenCode Free-Model Provider)

PauseGraph requires **zero paid API keys**:
- **Local speech-to-text:** `faster-whisper` (`base.en`, `word_timestamps=True`, `vad_filter=False` so mid-clause silences stay visible, `initial_prompt` jargon biasing from DAG node labels). Auto-selects CUDA or falls back to CPU `int8`.
- **Acoustic DSP:** `numpy` + `scipy` RMS silence detection with adaptive noise-floor thresholding, trimmed speaker baseline WPM/pause calculation, and sentence-boundary breath filtering.
- **Optional LLM enrichment (DAG extraction & coaching drills):** Routes through the locally installed `opencode` CLI free-tier gateway with closed stdin, `--archived --standalone`, strict timeouts, ANSI stripping, and automatic fallback:
  1. `opencode/deepseek-v4.1-flash-free` *(default primary)*
  2. `opencode/nemotron-3.5-lightning-free`
  3. `opencode/big-pickle`
  4. Deterministic local NLP causal extractor *(100% offline fallback)*

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Start production server (serves API + built React UI on one origin)
.\start.ps1

# Optional: rebuild React frontend before launch
.\start.ps1 -RebuildFrontend
```

Open **http://127.0.0.1:8000** in Chrome or Edge.

### Running Tests
```powershell
.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Reproducing Benchmarks, Crossover Runs, Screenshots & Demo Video
```powershell
# Generate 30 controlled multi-voice TTS audio benchmark clips
.venv\Scripts\python.exe backend\scripts\generate_benchmark_data.py

# Run real Whisper + DSP + DAG evaluation vs keyword-only baseline
.venv\Scripts\python.exe backend\scripts\run_benchmark.py

# Run 5 made-up synthetic persona A/B crossover audio runs
.venv\Scripts\python.exe backend\scripts\generate_crossover_study.py

# With server running on http://127.0.0.1:8000:
.venv\Scripts\python.exe backend\scripts\capture_evidence.py
.venv\Scripts\python.exe backend\scripts\record_demo_video.py
```

---

## Project Structure

```text
pausegraph/
├── backend/
│   ├── app/
│   │   ├── main.py                       # FastAPI app + SPA static serving
│   │   ├── config.py                     # Paths, OpenCode chain & DSP thresholds
│   │   ├── db.py                         # SQLite schema & CRUD
│   │   ├── models.py                     # Pydantic v2 schemas
│   │   ├── providers/opencode_provider.py
│   │   ├── engine/                       # audio_io, transcriber, dsp, dag_builder, aligner, drill_generator, diff_engine, metrics
│   │   └── routers/                      # topics, sessions, benchmarks, studies, exports, llm
│   ├── scripts/                          # Benchmark, crossover, screenshot & demo video generators
│   └── tests/                            # pytest unit & integration suite
├── frontend/                             # React 18 + Vite + TypeScript studio UI
├── data/
│   ├── topics/                           # 5 curated CS/AI topics (B+ Trees, TCP, Backprop, Deadlocks, JWT)
│   ├── audio/                            # Benchmark, crossover, uploads, and sliced 3s replay clips
│   └── results/                          # Metrics JSON, matplotlib charts & 2-min MP4 demo video
├── docs/
│   ├── superpowers/specs/                # Design specification
│   ├── superpowers/plans/                # Implementation plan
│   ├── screenshots/                      # Real Playwright UI captures
│   └── milestones/                       # M1-M4 ready-to-submit milestone packs
└── start.ps1
```

---

## Data Transparency & Ethics Note

In line with the assignment guideline (*"Use only made-up data or data people agreed to share. Never include classmates' personal details."*):
- **30 Benchmark Clips:** Controlled synthetic spoken-audio fixtures generated with multi-voice neural TTS (`edge-tts`, offline SAPI fallback) and DSP-spliced silences/slowdowns/omissions, processed end-to-end through the real `faster-whisper` + DSP + DAG pipeline.
- **5 Crossover Study Runs (`P01`–`P05`):** Made-up synthetic persona audio runs processed through the real Attempt 1 → Attempt 2 PauseGraph pipeline. Measured readiness/gap counts come directly from the audio engine; quiz percentages are illustrative placeholder scores until live human participants record their sessions via the built-in **Log Live Participant** form.
- **Demo Video (`data/results/pausegraph_demo_2min.mp4`):** Real ~2-minute `1280×720` H.264/AAC recording of the live running application via Playwright + `ffmpeg`, including playback of an actual sliced `3-second` stumble clip.
