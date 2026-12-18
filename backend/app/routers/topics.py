from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app import db
from app.engine.dag_builder import build_concept_dag, extract_text_from_pdf_bytes, validate_dag
from app.models import Topic, TopicCreateRequest, TopicUpdateGraphRequest

router = APIRouter(prefix="/api/topics", tags=["topics"])


def _slug_id(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:24] or "topic"
    return f"{base}_{uuid.uuid4().hex[:6]}"


@router.get("", response_model=list[Topic])
def get_topics() -> list[Topic]:
    return db.list_topics()


@router.get("/{topic_id}", response_model=Topic)
def get_topic_detail(topic_id: str) -> Topic:
    topic = db.get_topic(topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    return topic


@router.post("", response_model=Topic)
def create_topic(req: TopicCreateRequest) -> Topic:
    nodes, edges, source = build_concept_dag(req.title, req.summary_notes, use_opencode=req.use_opencode)
    topic = Topic(
        id=_slug_id(req.title),
        title=req.title.strip(),
        domain=req.domain.strip() or "General",
        difficulty=req.difficulty.strip() or "Intermediate",
        summary_notes=req.summary_notes.strip(),
        nodes=nodes,
        edges=edges,
        dag_source=source,
    )
    return db.save_topic(topic)


@router.post("/upload", response_model=Topic)
async def upload_topic_file(
    title: str = Form(...),
    domain: str = Form("General"),
    use_opencode: bool = Form(True),
    file: UploadFile = File(...),
) -> Topic:
    raw = await file.read()
    fname = (file.filename or "").lower()
    if fname.endswith(".pdf"):
        text = extract_text_from_pdf_bytes(raw)
    else:
        text = raw.decode("utf-8", errors="replace")
    text = text.strip()
    if len(text) < 40:
        raise HTTPException(status_code=400, detail="Uploaded document has too little readable text (need >= 40 chars).")
    nodes, edges, source = build_concept_dag(title, text, use_opencode=use_opencode)
    topic = Topic(
        id=_slug_id(title),
        title=title.strip(),
        domain=domain.strip() or "General",
        difficulty="Custom",
        summary_notes=text[:15000],
        nodes=nodes,
        edges=edges,
        dag_source=source,
    )
    return db.save_topic(topic)


@router.put("/{topic_id}/graph", response_model=Topic)
def update_topic_graph(topic_id: str, req: TopicUpdateGraphRequest) -> Topic:
    topic = db.get_topic(topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    nodes, edges = validate_dag(req.nodes, req.edges)
    updated = topic.model_copy(update={"nodes": nodes, "edges": edges, "dag_source": "user-edited"})
    return db.save_topic(updated)


@router.delete("/{topic_id}")
def remove_topic(topic_id: str) -> dict:
    if not db.delete_topic(topic_id):
        raise HTTPException(status_code=404, detail="Topic not found")
    return {"deleted": True, "id": topic_id}
