# Milestone 3 Submission Pack — Build Week 6
**Timed Before vs After crossover topic tests (5 made-up synthetic persona runs per OfEd policy) and top false-alarm, transcription, and UI fixes shipped.**

---

### 1. What you did for this milestone, in a few lines
I built the balanced **A/B Crossover Study Runner** (`frontend/src/pages/CrossoverPage.tsx`, `backend/app/routers/studies.py`) supporting both made-up persona fixtures and live human participant logging (`POST /api/studies/runs`). Following the assignment rule (*"Use only made-up data or data people agreed to share. Never include classmates' personal details."*), I generated **5 synthetic persona runs (`P01–P05`)** across reversed topic orders (`B+ Trees ↔ TCP Congestion Control`, 10 real multi-voice `.wav` files for Attempt 1 & Attempt 2) and processed every audio file end-to-end through PauseGraph.

### 2. The work itself (link / screenshots)
- Study runner & chart: `data/results/crossover_study.json`, `data/results/crossover_lift_chart.png`
- Screenshots: `docs/screenshots/05_crossover_study.png`, `docs/screenshots/03_studio_diff_view.png`
- **Results (clearly separating measured audio outputs vs illustrative persona quiz entries):**
  - **Measured DAG Readiness (real PauseGraph audio pipeline):** Mean Attempt 1 **`81.4`** → Attempt 2 **`95.7`** (`mean_gaps_caught = 2.0` per run; e.g., `P04` jumped `64 → 100`).
  - **Made-up persona quiz scores (placeholder until live classmates run):** Mean **`56.7%`** → **`86.6%`** (`+30.0 pp`).
- **Top false-alarm, transcription & UI fixes shipped:**
  1. **Transcription jargon bias:** Added DAG node titles + keywords into Whisper `initial_prompt` so terms like `CWND`, `ssthresh`, and `Base64URL` transcribe accurately.
  2. **False-alarm reduction:** Replaced naive 5-word WPM with character-weighted 8-word articulation rate, ignored non-boundary words ending in `.` (`is.`, `with.`, `are...`), removed standalone `"wait"` false triggers on OS `"wait-for graph"`, and added single-owner stall assignment (`80 → 12` benchmark errors!).
  3. **UI clarity:** Added automatic focus on the first Red/Amber node after analysis, Attempt 1 vs. Attempt 2 DiffView table, and explicit synthetic-data transparency banners.

### 3. What happened when someone tried it, if anyone did
No live classmates' personal data or identities are included. All 5 seeded runs (`P01–P05`) are **synthetic/made-up persona audio runs** processed cleanly through the real Whisper + DSP + DAG pipeline, and the **Log Live Participant** form lets real testers replace or append genuine runs anytime.

### 4. What you learnt, and what you will do next
Balanced crossover ordering (`3` runs `B+ Trees → TCP`, `2` runs `TCP → B+ Trees`) prevents topic difficulty from skewing before-vs-after evaluation, and separating acoustic/audio pipeline measurements from placeholder quiz scores keeps reporting strictly honest. Next (Milestone 4), I will finalize the clickable 3-second replay, exports, README, and narrated 2-minute MP4 demo video.

### 5. Your AI-use note
AI tool used: Antigravity / Gemini helped build the crossover runner, generate the 5 synthetic persona audio runs (`edge-tts`), apply the false-alarm/transcription fixes, and render `crossover_lift_chart.png`. All Attempt 1 and Attempt 2 readiness scores were computed by executing the real PauseGraph audio pipeline locally; no real human classmates were claimed or fabricated.
