from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from app.config import DB_PATH, TOPICS_DIR
from app.models import CrossoverRunInput, SessionAnalysis, SessionSummary, Topic


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    target = db_path or DB_PATH
    conn = sqlite3.connect(str(target), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    with get_conn(target) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS topics (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                domain TEXT NOT NULL DEFAULT 'General',
                difficulty TEXT NOT NULL DEFAULT 'Intermediate',
                summary_notes TEXT NOT NULL,
                nodes_json TEXT NOT NULL,
                edges_json TEXT NOT NULL,
                quiz_json TEXT NOT NULL DEFAULT '[]',
                dag_source TEXT NOT NULL DEFAULT 'curated',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                topic_id TEXT NOT NULL,
                topic_title TEXT NOT NULL,
                attempt_number INTEGER NOT NULL DEFAULT 1,
                parent_session_id TEXT,
                speaker_label TEXT NOT NULL DEFAULT 'Local Speaker',
                is_synthetic INTEGER NOT NULL DEFAULT 0,
                audio_path TEXT NOT NULL,
                duration_s REAL NOT NULL,
                readiness_score REAL NOT NULL,
                green_count INTEGER NOT NULL,
                amber_count INTEGER NOT NULL,
                red_count INTEGER NOT NULL,
                slate_count INTEGER NOT NULL,
                transcript TEXT NOT NULL,
                analysis_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS crossover_runs (
                participant_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                topic_before_id TEXT NOT NULL,
                topic_after_id TEXT NOT NULL,
                quiz_before_score REAL NOT NULL,
                quiz_after_score REAL NOT NULL,
                gaps_caught_after INTEGER NOT NULL,
                attempt1_readiness REAL NOT NULL DEFAULT 0,
                attempt2_readiness REAL NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                is_synthetic INTEGER NOT NULL DEFAULT 0,
                session_before_id TEXT,
                session_after_id TEXT,
                created_at TEXT NOT NULL
            );
            """
        )


def seed_curated_topics(db_path: Path | None = None) -> int:
    target = db_path or DB_PATH
    init_db(target)
    seeded = 0
    for path in sorted(TOPICS_DIR.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        with get_conn(target) as conn:
            exists = conn.execute("SELECT 1 FROM topics WHERE id = ?", (raw["id"],)).fetchone()
            if exists:
                continue
            conn.execute(
                """
                INSERT INTO topics (id, title, domain, difficulty, summary_notes, nodes_json, edges_json, quiz_json, dag_source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    raw["id"],
                    raw["title"],
                    raw.get("domain", "General"),
                    raw.get("difficulty", "Intermediate"),
                    raw["summary_notes"],
                    json.dumps(raw["nodes"]),
                    json.dumps(raw["edges"]),
                    json.dumps(raw.get("transfer_quiz", [])),
                    "curated",
                    utc_now_iso(),
                ),
            )
            seeded += 1
    return seeded


def _row_to_topic(row: sqlite3.Row) -> Topic:
    return Topic(
        id=row["id"],
        title=row["title"],
        domain=row["domain"],
        difficulty=row["difficulty"],
        summary_notes=row["summary_notes"],
        nodes=json.loads(row["nodes_json"]),
        edges=json.loads(row["edges_json"]),
        transfer_quiz=json.loads(row["quiz_json"]),
        dag_source=row["dag_source"],
        created_at=row["created_at"],
    )


def list_topics(db_path: Path | None = None) -> list[Topic]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM topics ORDER BY dag_source = 'curated' DESC, created_at DESC").fetchall()
        return [_row_to_topic(r) for r in rows]


def get_topic(topic_id: str, db_path: Path | None = None) -> Topic | None:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
        return _row_to_topic(row) if row else None


def save_topic(topic: Topic, db_path: Path | None = None) -> Topic:
    created = topic.created_at or utc_now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO topics
            (id, title, domain, difficulty, summary_notes, nodes_json, edges_json, quiz_json, dag_source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                topic.id,
                topic.title,
                topic.domain,
                topic.difficulty,
                topic.summary_notes,
                json.dumps([n.model_dump() for n in topic.nodes]),
                json.dumps([e.model_dump() for e in topic.edges]),
                json.dumps([q.model_dump() for q in topic.transfer_quiz]),
                topic.dag_source,
                created,
            ),
        )
    return topic.model_copy(update={"created_at": created})


def delete_topic(topic_id: str, db_path: Path | None = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
        return cur.rowcount > 0


def save_session(analysis: SessionAnalysis, audio_path: str, db_path: Path | None = None) -> SessionAnalysis:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO sessions
            (id, topic_id, topic_title, attempt_number, parent_session_id, speaker_label, is_synthetic,
             audio_path, duration_s, readiness_score, green_count, amber_count, red_count, slate_count,
             transcript, analysis_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                analysis.id,
                analysis.topic_id,
                analysis.topic_title,
                analysis.attempt_number,
                analysis.parent_session_id,
                analysis.speaker_label,
                1 if analysis.is_synthetic else 0,
                audio_path,
                analysis.duration_s,
                analysis.readiness_score,
                analysis.green_count,
                analysis.amber_count,
                analysis.red_count,
                analysis.slate_count,
                analysis.transcript,
                analysis.model_dump_json(),
                analysis.created_at,
            ),
        )
    return analysis


def list_sessions(topic_id: str | None = None, limit: int = 50, db_path: Path | None = None) -> list[SessionSummary]:
    with get_conn(db_path) as conn:
        if topic_id:
            rows = conn.execute(
                "SELECT * FROM sessions WHERE topic_id = ? ORDER BY created_at DESC LIMIT ?",
                (topic_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            SessionSummary(
                id=r["id"],
                topic_id=r["topic_id"],
                topic_title=r["topic_title"],
                attempt_number=r["attempt_number"],
                parent_session_id=r["parent_session_id"],
                speaker_label=r["speaker_label"],
                is_synthetic=bool(r["is_synthetic"]),
                duration_s=r["duration_s"],
                readiness_score=r["readiness_score"],
                green_count=r["green_count"],
                amber_count=r["amber_count"],
                red_count=r["red_count"],
                slate_count=r["slate_count"],
                created_at=r["created_at"],
            )
            for r in rows
        ]


def get_session(session_id: str, db_path: Path | None = None) -> tuple[SessionAnalysis, Path] | None:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT analysis_json, audio_path FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not row:
            return None
        return SessionAnalysis.model_validate_json(row["analysis_json"]), Path(row["audio_path"])


def upsert_crossover_run(item: CrossoverRunInput, db_path: Path | None = None) -> dict:
    created = utc_now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO crossover_runs
            (participant_id, display_name, topic_before_id, topic_after_id, quiz_before_score,
             quiz_after_score, gaps_caught_after, attempt1_readiness, attempt2_readiness,
             notes, is_synthetic, session_before_id, session_after_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.participant_id,
                item.display_name,
                item.topic_before_id,
                item.topic_after_id,
                item.quiz_before_score,
                item.quiz_after_score,
                item.gaps_caught_after,
                item.attempt1_readiness,
                item.attempt2_readiness,
                item.notes,
                1 if item.is_synthetic else 0,
                item.session_before_id,
                item.session_after_id,
                created,
            ),
        )
    return {**item.model_dump(), "created_at": created}


def list_crossover_runs(db_path: Path | None = None) -> list[dict]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM crossover_runs ORDER BY participant_id ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_synthetic"] = bool(d["is_synthetic"])
            out.append(d)
        return out
