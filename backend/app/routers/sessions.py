from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from app import db
from app.config import CLIPS_DIR, MIN_AUDIO_SECONDS, UPLOADS_DIR
from app.engine.aligner import align_transcript_to_dag
from app.engine.audio_io import convert_to_wav16k, get_duration_s, load_wav_mono, save_wav_slice
from app.engine.diff_engine import compute_session_diff
from app.engine.drill_generator import generate_micro_drill
from app.engine.dsp import analyze_dsp
from app.engine.transcriber import transcribe_with_timestamps
from app.models import DrillPromptResponse, SessionAnalysis, SessionDiff, SessionSummary

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _stream_file_range(path: Path, request: Request, media_type: str = "audio/wav"):
    """Full HTTP Byte-Range streaming so HTML5 <audio> scrubbing works reliably in all browsers."""
    file_size = path.stat().st_size
    range_header = request.headers.get("range")
    if not range_header:
        return FileResponse(path, media_type=media_type, headers={"Accept-Ranges": "bytes"})

    try:
        units, rng = range_header.split("=", 1)
        if units.strip().lower() != "bytes":
            raise ValueError("Unsupported range unit")
        start_s, end_s = rng.split("-", 1)
        start = int(start_s) if start_s else 0
        end = int(end_s) if end_s else file_size - 1
        start = max(0, min(start, file_size - 1))
        end = max(start, min(end, file_size - 1))
    except Exception:
        return FileResponse(path, media_type=media_type, headers={"Accept-Ranges": "bytes"})

    length = end - start + 1

    def iter_bytes():
        with open(path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
    }
    return StreamingResponse(iter_bytes(), status_code=206, headers=headers, media_type=media_type)


def run_analysis_pipeline(
    *,
    topic_id: str,
    wav_path: Path,
    speaker_label: str = "Local Speaker",
    attempt_number: int = 1,
    parent_session_id: str | None = None,
    is_synthetic: bool = False,
    session_id: str | None = None,
) -> SessionAnalysis:
    topic = db.get_topic(topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    duration_s = get_duration_s(wav_path)
    warnings: list[str] = []
    if duration_s < MIN_AUDIO_SECONDS:
        warnings.append(
            f"Recording is short ({duration_s:.1f}s); speak 45-90s for best speaker baseline calibration."
        )

    samples, sr = load_wav_mono(wav_path)
    jargon = [n.label for n in topic.nodes]
    for n in topic.nodes:
        jargon.extend(n.keywords[:3])

    transcript, words, model_label = transcribe_with_timestamps(wav_path, jargon_terms=jargon)
    if len(words) < 10:
        warnings.append("Very few words detected; check mic volume or background noise.")

    dsp = analyze_dsp(samples, sr, words)
    if dsp.snr_db < 10.0 and dsp.word_count > 0:
        warnings.append(f"Low signal-to-noise ratio ({dsp.snr_db:.1f} dB); adaptive noise floor applied.")

    node_alignments, edge_alignments, readiness = align_transcript_to_dag(
        topic.nodes, topic.edges, words, dsp
    )

    sid = session_id or f"ses_{uuid.uuid4().hex[:10]}"
    analysis = SessionAnalysis(
        id=sid,
        topic_id=topic.id,
        topic_title=topic.title,
        attempt_number=attempt_number,
        parent_session_id=parent_session_id,
        speaker_label=speaker_label,
        is_synthetic=is_synthetic,
        duration_s=round(duration_s, 3),
        readiness_score=readiness,
        green_count=sum(1 for n in node_alignments if n.status == "fluent_covered"),
        amber_count=sum(1 for n in node_alignments if n.status == "fluent_skip"),
        red_count=sum(1 for n in node_alignments if n.status == "acoustic_stumble"),
        slate_count=sum(1 for n in node_alignments if n.status == "unmentioned"),
        created_at=db.utc_now_iso(),
        transcript=transcript,
        words=words,
        dsp=dsp,
        node_alignments=node_alignments,
        edge_alignments=edge_alignments,
        whisper_model=model_label,
        warnings=warnings,
        audio_url=f"/api/sessions/{sid}/audio",
    )
    db.save_session(analysis, str(wav_path))
    return analysis


@router.get("", response_model=list[SessionSummary])
def list_sessions(topic_id: str | None = None, limit: int = 50) -> list[SessionSummary]:
    return db.list_sessions(topic_id=topic_id, limit=limit)


@router.post("/analyze", response_model=SessionAnalysis)
async def analyze_audio(
    topic_id: str = Form(...),
    speaker_label: str = Form("Local Speaker"),
    attempt_number: int = Form(1),
    parent_session_id: str | None = Form(None),
    is_synthetic: bool = Form(False),
    file: UploadFile = File(...),
) -> SessionAnalysis:
    sid = f"ses_{uuid.uuid4().hex[:10]}"
    suffix = Path(file.filename or "audio.webm").suffix or ".webm"
    raw_path = UPLOADS_DIR / f"{sid}_raw{suffix}"
    wav_path = UPLOADS_DIR / f"{sid}.wav"
    data = await file.read()
    if len(data) < 1000:
        raise HTTPException(status_code=400, detail="Audio file is empty or too small.")
    raw_path.write_bytes(data)
    try:
        convert_to_wav16k(raw_path, wav_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not decode audio: {exc}")
    finally:
        if raw_path.exists():
            raw_path.unlink(missing_ok=True)

    return run_analysis_pipeline(
        topic_id=topic_id,
        wav_path=wav_path,
        speaker_label=speaker_label.strip() or "Local Speaker",
        attempt_number=attempt_number,
        parent_session_id=parent_session_id or None,
        is_synthetic=is_synthetic,
        session_id=sid,
    )


@router.get("/{session_id}", response_model=SessionAnalysis)
def get_session_detail(session_id: str) -> SessionAnalysis:
    rec = db.get_session(session_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Session not found")
    return rec[0]


@router.get("/{session_id}/audio")
def stream_session_audio(session_id: str, request: Request):
    rec = db.get_session(session_id)
    if not rec or not rec[1].exists():
        raise HTTPException(status_code=404, detail="Audio file not found")
    return _stream_file_range(rec[1], request, media_type="audio/wav")


@router.get("/{session_id}/clip")
def stream_stumble_clip(
    session_id: str,
    request: Request,
    start: float = Query(..., ge=0.0),
    end: float = Query(..., gt=0.0),
):
    rec = db.get_session(session_id)
    if not rec or not rec[1].exists():
        raise HTTPException(status_code=404, detail="Audio file not found")
    s_key = int(round(start * 100))
    e_key = int(round(end * 100))
    clip_path = CLIPS_DIR / f"{session_id}_{s_key}_{e_key}.wav"
    if not clip_path.exists():
        save_wav_slice(rec[1], clip_path, start, end)
    return _stream_file_range(clip_path, request, media_type="audio/wav")


@router.get("/{session_id}/drill/{node_id}", response_model=DrillPromptResponse)
def get_node_drill(session_id: str, node_id: str, use_opencode: bool = False) -> DrillPromptResponse:
    rec = db.get_session(session_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Session not found")
    analysis = rec[0]
    topic = db.get_topic(analysis.topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    node = next((n for n in topic.nodes if n.id == node_id), None)
    align = next((a for a in analysis.node_alignments if a.node_id == node_id), None)
    if not node or not align:
        raise HTTPException(status_code=404, detail="Node not found in session")
    return generate_micro_drill(topic.title, node, align, use_opencode=use_opencode)


@router.get("/{before_id}/diff/{after_id}", response_model=SessionDiff)
def get_session_diff(before_id: str, after_id: str) -> SessionDiff:
    r1 = db.get_session(before_id)
    r2 = db.get_session(after_id)
    if not r1 or not r2:
        raise HTTPException(status_code=404, detail="One or both sessions not found")
    return compute_session_diff(r1[0], r2[0])
