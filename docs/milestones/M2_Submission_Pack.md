# Milestone 2 Submission Pack — Build Week 4
**Core PauseGraph engine works: speaker-normalized hesitation detector aligns vocal stumbles and skipped causal edges onto a visual DAG and hits >= 0.80 F1 on 30 benchmark recordings.**

---

### 1. What you did for this milestone, in a few lines
I built the speaker-normalized hesitation and causal-skip alignment engine (`backend/app/engine/dsp.py`, `backend/app/engine/aligner.py`, `backend/app/engine/dag_builder.py`) and interactive SVG Causal DAG (`frontend/src/components/ConceptDAG.tsx`). It classifies each concept node as **Green** (`fluent_covered`), **Amber** (`fluent_skip` — bypassed node or smoothly skipped causal bridge), **Red** (`acoustic_stumble` — mid-clause pause spike, self-repair, or severe pace collapse), or **Slate** (`unmentioned`). I generated 30 controlled multi-voice neural TTS `.wav` clips (`BM01–BM30`, 6 voices across US/IN/UK accents with DSP-spliced `1.5–1.65s` stalls, slowdowns, and omitted causal bridges) and ran every clip end-to-end through real `faster-whisper` + RMS DSP + DAG alignment.

### 2. The work itself (link / screenshots)
- Benchmark dataset & manifest (synthetic controlled audio fixtures): `data/audio/benchmark/manifest.json` (`30` playable `.wav` files)
- Results & chart: `data/results/benchmark_results.json`, `data/results/benchmark_f1_chart.png`
- Screenshots: `docs/screenshots/02_studio_xray_red_amber.png`, `docs/screenshots/04_benchmark_lab.png`
- **Real measured metrics (`n=186` ground-truth concept nodes across 30 clips):**
  - Transcript-Only Keyword Baseline: **Macro-F1 `0.4325`**
  - PauseGraph (Final): **Macro-F1 `0.8647`**, **Accuracy `0.9355`** (`12/186` errors, **`+43.22 pp` lift** over baseline)
  - Per-class F1: `fluent_covered` **`0.9608`** (`n=154`), `fluent_skip` **`0.8333`** (`n=17`), `acoustic_stumble` **`0.8000`** (`n=15`)

### 3. What happened when someone tried it, if anyone did
On the synthetic 30-clip benchmark (no external human participants yet; made-up/TTS data only per assignment policy), v0 initially scored only **Macro-F1 `0.5723`** (`80/186` errors, `acoustic_stumble` precision `0.163`). Inspecting real errors exposed three bugs: (1) 5-word WPM penalized long technical words like `retransmission`, (2) standalone `"wait"` matched OS term `"wait-for graph"`, and (3) Whisper inserted fake periods before mid-clause silences while single pauses bled across adjacent nodes. Fixing all three lifted Macro-F1 from `0.5723 → 0.7896 → 0.8647`.

### 4. What you learnt, and what you will do next
Running un-faked audio through Whisper revealed failure modes unit tests missed—especially Whisper turning `"uh"` into `"A"`/`"Our"` and hallucinating periods before pauses. Using true `25ms` RMS silence plus single-owner stall assignment solved it cleanly. Next (Milestone 3), I will run the balanced A/B crossover study workflow (`B+ Trees ↔ TCP Congestion Control`) and polish the repair drill loop.

### 5. Your AI-use note
AI tool used: Antigravity / Gemini helped write the benchmark generator (`edge-tts` + `ffmpeg`), evaluator script, and DSP/aligner refinements. All 30 `.wav` clips were genuinely transcribed by local `faster-whisper`, scored by `scikit-learn`, and verified locally through `run_benchmark.py` and `pytest` (`17/17` passed). Benchmark fixtures are transparently labeled as synthetic TTS audio, not human recordings.
