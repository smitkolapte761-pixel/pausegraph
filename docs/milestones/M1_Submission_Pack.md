# Milestone 1 Submission Pack — Build Week 2
**It runs: browser mic recorder, local word-timestamp transcriber, baseline pause/WPM extractor, and basic concept-node checklist work end-to-end.**

*(Copy-paste sections 1–5 directly into the OfEd Milestone 1 assignment response. Attach screenshots from `docs/screenshots/` and link your repo.)*

---

### 1. What you did for this milestone, in a few lines
I built the working end-to-end MVP of **PauseGraph** (`FastAPI` + `SQLite` backend on Python `3.11` with a `React/Vite/TypeScript` UI served from `http://127.0.0.1:8000`). Users pick a curated CS/AI topic (or upload custom notes/PDFs), record live audio with the browser `MediaRecorder` mic widget (with live audio level meter or `.wav`/`.mp3`/`.webm` upload fallback), transcribe locally via `faster-whisper` (`base.en`, `word_timestamps=True`, `vad_filter=False`, jargon `initial_prompt` biasing, automatic CUDA→CPU `int8` fallback), extract a trimmed speaker baseline WPM and RMS silence profile, and check off concepts against the topic's causal node checklist.

### 2. The work itself (link / screenshots)
- Repo root: `C:\Users\SMIT\.gemini\antigravity\scratch\pausegraph` (run locally via `.\start.ps1`)
- Key modules: `backend/app/engine/audio_io.py`, `backend/app/engine/transcriber.py`, `backend/app/engine/dsp.py`, `frontend/src/components/MicRecorder.tsx`
- Evidence screenshots: `docs/screenshots/01_studio_topic_ready.png`, `docs/screenshots/07_opencode_modal.png`
- Verified automated tests: `17/17` passing (`pytest backend/tests -v`), including HTTP `206` Byte-Range audio streaming and short/noisy audio handling.

### 3. What happened when someone tried it, if anyone did
No external human testers were involved yet for M1. I tested the end-to-end upload, transcription, silence detection, and checklist pipeline on local synthetic `.wav` fixtures (zero classmates' personal data). Early testing caught a real GPU runtime issue: `ctranslate2` detected the RTX 3050 GPU and loaded `WhisperModel`, then crashed lazily on missing `cublas64_12.dll` during inference—fixed via a pre-check and automatic CPU `int8` fallback.

### 4. What you learnt, and what you will do next
I learned that `vad_filter=True` strips the very mid-clause pauses PauseGraph needs to detect, so keeping `vad_filter=False` and pairing Whisper timestamps with `25ms` RMS silence detection is essential. Next (Milestone 2), I will upgrade the checklist into an interactive color-coded Causal Concept DAG (`Green / Amber / Red`) and evaluate it on 30 controlled multi-voice spoken-audio benchmark clips against a transcript-only keyword baseline.

### 5. Your AI-use note
AI tool used: Antigravity / Gemini for backend/frontend scaffolding, test writing, and debugging the `cublas64_12.dll` fallback. Optional in-app DAG/drill enrichment uses the local zero-API-key `opencode` CLI (`opencode/deepseek-v4.1-flash-free` default with deterministic local NLP fallback). I executed all `pytest` suites, Whisper transcriptions, and live browser checks locally and fixed the CUDA fallback bug after real execution failed. No API keys, passwords, or personal data are included.
