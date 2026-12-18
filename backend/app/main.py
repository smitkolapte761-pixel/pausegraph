from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db
from app.config import FRONTEND_DIST_DIR
from app.routers import benchmarks, exports, llm, sessions, studies, topics


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    db.seed_curated_topics()
    yield


app = FastAPI(
    title="PauseGraph API",
    version="1.0.0",
    description="Vocal-Hesitation and Causal-Skip X-Ray for Live Explanations (Zero-API-Key OpenCode Edition)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "pausegraph", "version": "1.0.0"}


app.include_router(topics.router)
app.include_router(sessions.router)
app.include_router(benchmarks.router)
app.include_router(studies.router)
app.include_router(exports.router)
app.include_router(llm.router)

# Serve built React SPA on same origin when available
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve())):
            return FileResponse(candidate)
        index_html = FRONTEND_DIST_DIR / "index.html"
        if index_html.exists():
            return FileResponse(index_html)
        raise HTTPException(status_code=404, detail="Frontend build missing")
