# PauseGraph v1.0 Implementation Plan

> **For agentic workers:** Native execution in this session (single cohesive repo with tightly coupled DSP, DAG, API, and UI schemas), followed by full automated test, real-audio benchmark, Playwright E2E, visual inspection, and video verification.

**Goal:** Ship production-ready PauseGraph v1.0 — zero-API-key OpenCode free-model provider + local `faster-whisper` & speaker-normalized DSP + interactive React DAG studio + 30-clip benchmark + 5-persona crossover study + narrated 2-minute `.mp4` demo video + M1–M4 evidence packs.

**Architecture:** FastAPI + SQLite (`backend/`) with isolated Python 3.11 `.venv` (`uv`), serving a built React/Vite/TypeScript SPA (`frontend/dist`) on `http://127.0.0.1:8000`. OpenCode CLI (`opencode/deepseek-v4.1-flash-free`) handles optional LLM DAG/drill/quiz enrichment with automatic fallback to deterministic local NLP.

**Tech Stack:** Python 3.11, FastAPI, Uvicorn, Pydantic v2, SQLite, `faster-whisper`, `numpy`, `scipy`, `networkx`, `scikit-learn`, `pypdf`, `edge-tts`, `matplotlib`, `pytest`, `playwright`, `ffmpeg`, React 19, Vite, TypeScript, Tailwind CSS (or clean CSS variables + Lucide icons).

**Spec:** `docs/superpowers/specs/2026-12-19-pausegraph-design.md`

## Global Constraints
- Zero paid API keys; use installed `opencode v2.6.0` free models (`deepseek-v4.1-flash-free` primary) with `stdin=DEVNULL`, `--archived --standalone`, strict timeouts, and deterministic offline fallback.
- Use only made-up/synthetic data for seeded benchmarks and crossover runs, explicitly labeled as synthetic/made-up everywhere.
- Never fake F1 scores or bypass the live audio pipeline; every benchmark/study result must be computed by running real `.wav` audio through the actual engine.
- Backend Python 3.11 via `uv`; `ffmpeg` for 16kHz PCM normalization, clipping, and MP4 muxing.

## Review Focus
1. Very short (`<12s`) or silent audio uploads must return a clear validation message instead of dividing by zero in baseline WPM.
2. `vad_filter=False` on `faster-whisper` so mid-clause silences stay visible in timestamps, paired with RMS noise-floor adaptation for fan/room noise.
3. HTTP `Range` header support on `/api/sessions/{id}/audio` and exact bounds clamping (`max(0, t-1.2)` to `min(dur, t+2.0)`) on `/clip`.
4. `opencode` CLI hang/timeout/ANSI garbage must fall back cleanly to the next free model or deterministic local DAG builder within timeout.
5. Technical jargon (`B+ tree`, `CWND`, `backpropagation`, `deadlock`, `JWT`) boosted via `initial_prompt` from DAG node titles.

---

### Task 1: Workspace & Python 3.11 Environment + Seed Topics
- Create `requirements.txt`, `uv venv --python 3.11 .venv`, install backend dependencies, initialize `git` repo with `.gitignore`.
- Create 5 curated CS/AI technical topics in `data/topics/` (`bplus_trees.json`, `tcp_congestion.json`, `backpropagation.json`, `os_deadlocks.json`, `jwt_auth.json`) with rich notes, `6–8` causal nodes, directed edges + mechanism keywords, micro-repair drills, and 6-question transfer quizzes.

### Task 2: OpenCode Free-Model Provider & Deterministic Local NLP (`opencode_provider.py`, `dag_builder.py`, `drill_generator.py`)
- Implement `opencode_provider.py` with dynamic binary discovery, ANSI stripping, JSON extraction, fallback chain (`deepseek-v4.1-flash-free` -> `nemotron-3.5-lightning-free` -> `big-pickle`), strict timeout, and live status caching.
- Implement `dag_builder.py` (text/MD/PDF -> `6–10` node DAG via OpenCode or local deterministic extractor) and `drill_generator.py`.
- Unit tests in `backend/tests/test_opencode_provider.py` and DAG validation.

### Task 3: Audio IO, Local Transcriber, Speaker-Normalized DSP, Aligner & Metrics
- Implement `audio_io.py`, `transcriber.py`, `dsp.py`, `aligner.py`, `diff_engine.py`, `metrics.py`.
- Unit tests in `test_dsp.py`, `test_dag_aligner.py`, `test_metrics_diff.py` covering short audio, fan noise, sentence breaths vs mid-clause stumbles, WPM collapse, fluent causal skips, self-repairs, Attempt 1 vs 2 diffs, and F1 vs keyword baseline.

### Task 4: SQLite Persistence & FastAPI REST API + Static SPA Mount
- Implement `config.py`, `models.py`, `db.py`, all 6 routers (`topics`, `sessions`, `benchmarks`, `studies`, `exports`, `llm`), and `main.py`.
- Support HTTP `Range` audio streaming, `3s` stumble clip extraction, JSON/Markdown/HTML/PDF readiness report export.
- Integration tests in `backend/tests/test_api.py`.

### Task 5: Production React/Vite/TypeScript Frontend
- Build crisp studio UI (`App.tsx`, `ConceptDAG.tsx`, `AudioTimeline.tsx`, `MicRecorder.tsx`, `NodeInspector.tsx`, `DiffView.tsx`, `OpenCodeModal.tsx`) and 4 pages (`StudioPage`, `BenchmarkPage`, `CrossoverPage`, `ExportPage`).
- Build cleanly (`npm run build`) and verify served from FastAPI at `http://127.0.0.1:8000`.

### Task 6: Generate 30 Real Spoken-Audio Benchmark Clips & Tune Real F1
- Build & run `generate_benchmark_data.py` using multi-voice `edge-tts` (neural voices across accents, offline SAPI fallback) + real DSP-spliced stumbles, WPM slowdowns, filler injections, and omitted causal edges.
- Run `run_benchmark.py` through the real `faster-whisper` + DSP + DAG pipeline, compare against transcript-only keyword baseline, save charts + confusion matrix + metrics JSON, and honestly tune thresholds if needed to exceed `0.80` macro-F1 without overfitting.

### Task 7: Run 5-Persona Synthetic Crossover Study & Export M1–M4 Evidence
- Build & run `generate_crossover_study.py` for 5 made-up personas (`P01`–`P05`, balanced A/B crossover on `B+ Trees` vs `TCP Congestion Control`), processing real `.wav` Attempt 1 and Attempt 2 audio through PauseGraph, recording drill completion, quiz results, and Before/After lift chart (transparently labeled as synthetic/made-up).
- Run `capture_evidence.py` with Playwright to capture crisp screenshots of all 4 screens, interactive node replay, diff view, benchmark chart, and crossover chart.

### Task 8: Record Real 2-Minute Narrated `.mp4` Demo Video, Docs & Final Verification
- Build & run `record_demo_video.py` driving the live app via Playwright + `edge-tts` narration + `ffmpeg` producing `data/results/pausegraph_demo_2min.mp4` (`~120s`, `1280x720`, H.264/AAC).
- Write `README.md`, `start.ps1`, and ready-to-submit `docs/milestones/M1_Submission_Pack.md` through `M4_Submission_Pack.md`.
- Run full `pytest`, `npm run build`, live HTTP smoke checks, video metadata check, and visually inspect screenshots + demo frames.
