from __future__ import annotations

import io
import sys
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db
from app.main import app
from app.models import WordTimestamp


def _make_wav_bytes(duration_s: float = 10.0, sr: int = 16000) -> bytes:
    t = np.linspace(0, duration_s, int(duration_s * sr), endpoint=False)
    sig = 0.2 * np.sin(2 * np.pi * 240 * t)
    sig[int(2.0 * sr) : int(3.6 * sr)] = 0.0
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_end_to_end_api_flow(tmp_path):
    test_db = tmp_path / "test.db"
    with patch.object(db, "DB_PATH", test_db):
        db.seed_curated_topics(test_db)
        with TestClient(app) as client:
            assert client.get("/api/health").status_code == 200
            topics = client.get("/api/topics").json()
            assert len(topics) >= 5
            bplus = next(t for t in topics if t["id"] == "bplus_trees")

            # Custom deterministic topic creation (no LLM needed)
            created = client.post(
                "/api/topics",
                json={
                    "title": "Binary Search Mechanics",
                    "domain": "Algorithms",
                    "summary_notes": (
                        "Binary search requires a sorted array so comparisons discard half the range. "
                        "Therefore checking the middle element shrinks the interval logarithmically. "
                        "Because low and high converge cleanly, missing targets terminate reliably."
                    ),
                    "use_opencode": False,
                },
            )
            assert created.status_code == 200
            assert len(created.json()["nodes"]) >= 3

            # Mock transcriber to avoid model latency during unit API check
            fake_words = [
                WordTimestamp(word=w, start=round(0.2 + i * 0.35, 3), end=round(0.45 + i * 0.35, 3))
                for i, w in enumerate(
                    "Disk pages have slow seeks so internal separator nodes boost fanout and keep balanced height. "
                    "Leaves store data records and connect via linked neighbor chain for sequential range scan between values.".split()
                )
            ]
            # Insert gap at 2.0..3.6 around internal separator
            for i in range(6, len(fake_words)):
                fake_words[i] = fake_words[i].model_copy(
                    update={"start": round(fake_words[i].start + 1.4, 3), "end": round(fake_words[i].end + 1.4, 3)}
                )

            wav_bytes = _make_wav_bytes(12.0)
            with patch(
                "app.routers.sessions.transcribe_with_timestamps",
                return_value=(" ".join(w.word for w in fake_words), fake_words, "mock-base.en"),
            ):
                r = client.post(
                    "/api/sessions/analyze",
                    data={"topic_id": bplus["id"], "speaker_label": "Unit Test", "attempt_number": "1"},
                    files={"file": ("sample.wav", wav_bytes, "audio/wav")},
                )
            assert r.status_code == 200
            ses = r.json()
            sid = ses["id"]
            assert ses["duration_s"] >= 11.5

            # HTTP Range audio streaming
            ar = client.get(f"/api/sessions/{sid}/audio", headers={"Range": "bytes=0-1023"})
            assert ar.status_code == 206
            assert ar.headers.get("accept-ranges") == "bytes"
            assert len(ar.content) == 1024

            # 3-second stumble clip endpoint
            cr = client.get(f"/api/sessions/{sid}/clip?start=1.0&end=4.2")
            assert cr.status_code == 200

            # Drill endpoint
            dr = client.get(f"/api/sessions/{sid}/drill/internal_keys")
            assert dr.status_code == 200
            assert "drill_prompt" in dr.json()

            # Export markdown & JSON
            md = client.get(f"/api/exports/session/{sid}/markdown")
            assert md.status_code == 200 and "PauseGraph Readiness Report" in md.text

            # LLM status check (zero API key!)
            llm_r = client.get("/api/llm/status")
            assert llm_r.status_code == 200
            assert llm_r.json()["uses_api_key"] is False
            assert llm_r.json()["provider"] == "opencode"
