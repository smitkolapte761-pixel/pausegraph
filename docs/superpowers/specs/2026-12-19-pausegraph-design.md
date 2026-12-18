# PauseGraph v1.0 — Design Specification

**Date:** 2026-12-19  
**Project Root:** `C:\Users\SMIT\.gemini\antigravity\scratch\pausegraph`  
**Status:** Approved for full production implementation

## 1. Intent & Why
Students and engineers routinely experience the *illusion of explanatory depth*: reading notes feels fluent until they explain a topic out loud in a viva, oral exam, or interview and stall mid-sentence or skip the core causal step. Existing speech coaches count global filler words (`"um"`) without concept awareness; text-only AI tutors ignore vocal hesitation physics. **PauseGraph** aligns millisecond vocal hesitation physics directly onto a causal concept dependency DAG so users see *which exact concept* made them stumble (`Red`), *which bridge mechanism* they smoothly skipped (`Amber`), and can immediately hear their own `3-second` stumble clip and fix the gap.

## 2. Goals, Non-Goals & Anti-Goals
- **Goals:**
  - Full-stack production local web app: Python 3.11 `FastAPI` + `SQLite` + `faster-whisper` + `numpy`/`scipy` + `NetworkX` backend, served alongside a built `React + Vite + TypeScript` SPA on a single origin (`http://127.0.0.1:8000`).
  - **Zero paid API keys:** Integrate the user's installed `opencode v2.6.0` CLI free-model provider (`opencode/deepseek-v4.1-flash-free` primary, `opencode/nemotron-3.5-lightning-free` and `opencode/big-pickle` fallbacks), with a deterministic local NLP fallback so the app works 100% offline.
  - **Milestone 1 (W2):** Browser mic recorder (plus file upload), local word-timestamp transcription with DAG `initial_prompt` jargon biasing, speaker-normalized baseline pause/WPM extractor, and basic concept-node checklist working end-to-end.
  - **Milestone 2 (W4):** Interactive `6–10` node causal DAG (`Green` fluent & covered, `Amber` fluent hand-wave / causal skip, `Red` acoustic stumble, `Slate` unmentioned), 30-clip real audio benchmark (`PauseGraph` vs transcript-only keyword baseline, targeting `>= 0.80` macro-F1).
  - **Milestone 3 (W6):** Timed Before-vs-After A/B crossover study runner + 5 made-up persona audio crossover runs (clearly labeled as synthetic/made-up data per OfEd policy, swappable with live human recordings), plus top false-alarm, jargon-bias, and UI fixes.
  - **Milestone 4 (W8):** Clickable `3-second` audio-stumble replay directly on DAG nodes (HTTP byte-range + sliced `.wav`), micro-repair drill loop + Attempt 1 vs. Attempt 2 diff, exportable Markdown/JSON/HTML/PDF readiness report, clean repo README, real screenshots, and a real narrated `~120-second` `1280x720` `.mp4` demo video recorded from the live running app.
- **Non-Goals:** Cloud deployment, multi-tenant user auth, mobile native apps, storing external API keys.
- **Anti-Goals:** Fabricating real human testers, faking F1 numbers, hardcoding results instead of running audio through the real pipeline, hanging on external CLI/LLM calls without timeouts, crashing offline.

## 3. Architecture & Approaches
- **Chosen:** Approach 1 — Local-First `FastAPI + SQLite + faster-whisper` backend + `React/Vite/TypeScript` SPA served from FastAPI, with `opencode` CLI free-model provider (`stdin=DEVNULL`, `--archived --standalone`, strict timeouts) and deterministic local fallback.
- **Rejected:** Browser-only WebAssembly (`transformers.js` too slow and breaks reproducible Python/scipy benchmarking); cloud-API-only (breaks zero-key/offline portability).

## 4. Core Algorithms
1. **Audio Normalization (`audio_io.py`):** Convert uploaded `.webm`/`.mp3`/`.wav` via `ffmpeg` to 16kHz mono PCM WAV; estimate noise floor (10th percentile RMS) and SNR.
2. **Word-Timestamp Transcription (`transcriber.py`):** `faster-whisper` (`base.en` with `word_timestamps=True`, `vad_filter=False` so mid-clause pauses are never stripped from timestamps, `initial_prompt` seeded with DAG node labels). Auto-detect CUDA (`float16`) with graceful `cpu` (`int8`) fallback.
3. **Speaker-Normalized DSP (`dsp.py`):**
   - Compute per-word inter-word gaps and acoustic RMS silence intervals (`energy < max(noise_floor * 2.5, median_energy * 0.14)` for `>= 300ms`).
   - Compute trimmed speaker baseline WPM and median non-boundary pause gap (excluding extreme top/bottom 10% so early stumbles do not corrupt the baseline).
   - Separate sentence-boundary breath pauses (after `.`/`?`/`!` or complete clauses) from mid-clause hesitation spikes (`gap >= max(0.65s, 1.8 * baseline_gap)` or `gap >= 1.35s` inside an incomplete clause).
   - Detect rolling 5-word local WPM collapse (`<= 0.70 * baseline_wpm` with `>= 4` words in window) and disfluencies/self-repairs (`uh`, `um`, `er`, `wait`, `i mean`, `sorry`, `actually`, immediate word repetitions).
4. **DAG Extraction & Alignment (`dag_builder.py`, `aligner.py`):**
   - `6–10` ordered causal nodes + directed edges `(source, target, mechanism_label, mechanism_keywords)` via `opencode/deepseek-v4.1-flash-free` (validated JSON) or deterministic local causal extractor (headings, causal markers, key phrases).
   - Sliding spoken-clause window alignment combines exact/stemmed keyword hits + bigram/token Jaccard + optional TF-IDF cosine similarity to map nodes and edges to exact `[start_s, end_s]` spans.
   - Node classification:
     - `RED (acoustic_stumble)`: node mentioned AND acoustic stumble/pause-spike/WPM-collapse/self-repair falls within `[node_start - 1.2s, node_end + 0.8s]`.
     - `AMBER (fluent_skip)`: either an interior causal node bypassed between two spoken nodes, OR an outgoing/incoming edge whose `mechanism_keywords` were skipped despite smooth speech.
     - `GREEN (fluent_covered)`: node covered cleanly with no acoustic stumble and required mechanism present.
     - `SLATE (unmentioned)`: node never covered (e.g., recording stopped early).
5. **OpenCode Provider (`opencode_provider.py`):**
   - Locates `opencode.exe` dynamically, invokes `run --archived --standalone -m <model>` with `stdin=subprocess.DEVNULL` and strict timeout (`40s`).
   - Fallback order: `opencode/deepseek-v4.1-flash-free` -> `opencode/nemotron-3.5-lightning-free` -> `opencode/big-pickle` -> deterministic local fallback.
   - Never logs secrets; strips ANSI escape codes; parses fenced/bare JSON with Pydantic validation.

## 5. Transparent Data Policy (Matches OfEd Rubric)
- **30 Benchmark Clips:** Real playable multi-voice spoken `.wav` audio synthesized with `edge-tts` (neural voices across accents, fallback SAPI) + real DSP-spliced silences/slowdowns/disfluencies and omitted causal bridges. Labeled explicitly as synthetic controlled audio benchmark fixtures.
- **5 Crossover Study Runs:** 5 made-up persona profiles (`P01`–`P05`) with real spoken `.wav` audio run end-to-end through the real PauseGraph engine (balanced Topic A/B crossover). Clearly labeled as simulated/made-up persona data (no classmates' personal details).
- **Demo Video:** Real `~120s` `1280x720` H.264/AAC `.mp4` recorded via Playwright driving the live local web app + `ffmpeg` + natural TTS narration + embedded playback of a real `3-second` stumble clip.
