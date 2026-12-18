from __future__ import annotations

from typing import Any
from pydantic import BaseModel
from fastapi import APIRouter

from app.models import LLMStatusResponse
from app.providers.opencode_provider import get_opencode_provider

router = APIRouter(prefix="/api/llm", tags=["llm"])


class SelectModelRequest(BaseModel):
    model: str


@router.get("/status", response_model=LLMStatusResponse)
def get_llm_status(refresh: bool = False) -> LLMStatusResponse:
    provider = get_opencode_provider()
    if refresh:
        provider.list_free_models(force_refresh=True)
    return LLMStatusResponse(**provider.status())


@router.post("/model")
def select_llm_model(req: SelectModelRequest) -> dict[str, Any]:
    provider = get_opencode_provider()
    chosen = provider.set_model(req.model)
    return {"active_model": chosen, "uses_api_key": False}


@router.post("/probe")
def probe_llm() -> dict[str, Any]:
    provider = get_opencode_provider()
    try:
        out, model_used = provider.generate_text("Reply with OK only.", timeout_s=25)
        return {"ok": True, "model_used": model_used, "reply": out[:80]}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "fallback": "local-deterministic"}
