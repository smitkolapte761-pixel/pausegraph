from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, TypeVar

import httpx
from pydantic import BaseModel

from app.config import (
    OPENCODE_DEFAULT_MODEL,
    OPENCODE_ENABLED,
    OPENCODE_FALLBACK_CHAIN,
    OPENCODE_MODELS_URL,
    OPENCODE_TIMEOUT_SECONDS,
)

T = TypeVar("T", bound=BaseModel)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")
_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "").strip()


def extract_json_payload(raw_text: str) -> Any:
    """Extract a JSON object or array from plain or markdown-fenced LLM output."""
    cleaned = strip_ansi(raw_text)
    if not cleaned:
        raise ValueError("Empty response from OpenCode provider")

    # 1. Direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 2. Fenced block parse
    for match in _FENCE_RE.finditer(cleaned):
        candidate = match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    # 3. Balanced outermost braces/brackets
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = cleaned.find(open_ch)
        end = cleaned.rfind(close_ch)
        if start != -1 and end > start:
            candidate = cleaned[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue

    raise ValueError(f"Could not extract valid JSON from output: {cleaned[:180]!r}")


def find_opencode_exe() -> str | None:
    """Resolve the native opencode.exe binary on Windows/POSIX (avoiding cmd wrappers that hang)."""
    appdata = os.getenv("APPDATA", "")
    candidates = [
        Path(appdata) / "npm" / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe",
        Path(appdata) / "npm" / "opencode.exe",
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    found = shutil.which("opencode")
    if found and found.lower().endswith(".cmd"):
        sibling = Path(found).parent / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe"
        if sibling.exists():
            return str(sibling)
    return found


class OpenCodeProvider:
    """Zero-API-key OpenCode CLI free-model provider with fallback chain & offline safety."""

    def __init__(self, active_model: str = OPENCODE_DEFAULT_MODEL) -> None:
        self.active_model = active_model
        self.last_error: str | None = None
        self._cached_models: list[dict[str, str]] | None = None
        self._exe = find_opencode_exe()

    def refresh_exe(self) -> str | None:
        self._exe = find_opencode_exe()
        return self._exe

    def list_free_models(self, force_refresh: bool = False) -> list[dict[str, str]]:
        if self._cached_models is not None and not force_refresh:
            return self._cached_models

        models: list[dict[str, str]] = []
        try:
            resp = httpx.get(OPENCODE_MODELS_URL, timeout=6.0)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                for item in data:
                    mid = str(item.get("id", ""))
                    if "free" in mid or mid == "big-pickle":
                        full_id = mid if mid.startswith("opencode/") else f"opencode/{mid}"
                        models.append(
                            {
                                "id": full_id,
                                "name": str(item.get("name", mid)),
                                "description": str(item.get("description", "")),
                                "is_default": full_id == self.active_model,
                            }
                        )
        except Exception as exc:
            self.last_error = f"Model discovery failed: {exc}"

        if not models:
            for mid in OPENCODE_FALLBACK_CHAIN:
                models.append(
                    {
                        "id": mid,
                        "name": mid.split("/")[-1],
                        "description": "Built-in OpenCode free-tier fallback model",
                        "is_default": mid == self.active_model,
                    }
                )
        # Put active_model first, then recommended free order
        priority = {m: i for i, m in enumerate(OPENCODE_FALLBACK_CHAIN)}
        models.sort(key=lambda x: (0 if x["id"] == self.active_model else 1, priority.get(x["id"], 99), x["id"]))
        self._cached_models = models
        return models

    def set_model(self, model_id: str) -> str:
        normalized = model_id if model_id.startswith("opencode/") else f"opencode/{model_id}"
        self.active_model = normalized
        if self._cached_models:
            for m in self._cached_models:
                m["is_default"] = m["id"] == normalized
        return self.active_model

    def status(self) -> dict[str, Any]:
        exe = self.refresh_exe()
        return {
            "provider": "opencode",
            "cli_available": bool(exe) and OPENCODE_ENABLED,
            "cli_path": exe,
            "active_model": self.active_model,
            "fallback_chain": OPENCODE_FALLBACK_CHAIN,
            "available_free_models": self.list_free_models(),
            "last_error": self.last_error,
            "uses_api_key": False,
        }

    def generate_text(
        self,
        prompt: str,
        model: str | None = None,
        timeout_s: int = OPENCODE_TIMEOUT_SECONDS,
    ) -> tuple[str, str]:
        """Run prompt through OpenCode CLI with stdin closed and strict timeout.

        Returns (clean_output_text, model_used).
        """
        if not OPENCODE_ENABLED:
            raise RuntimeError("OpenCode provider disabled by environment")
        exe = self.refresh_exe()
        if not exe:
            raise RuntimeError("opencode CLI not found on this machine")

        models_to_try = []
        primary = model or self.active_model
        for candidate in [primary, *OPENCODE_FALLBACK_CHAIN]:
            if candidate not in models_to_try:
                models_to_try.append(candidate)

        last_exc: Exception | None = None
        for candidate in models_to_try:
            try:
                proc = subprocess.run(
                    [exe, "run", "--archived", "--standalone", "-m", candidate, prompt],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout_s,
                )
                if proc.returncode == 0 and strip_ansi(proc.stdout):
                    self.last_error = None
                    return strip_ansi(proc.stdout), candidate
                err_msg = strip_ansi(proc.stderr) or f"exit={proc.returncode}"
                last_exc = RuntimeError(f"{candidate}: {err_msg[:180]}")
            except subprocess.TimeoutExpired:
                last_exc = RuntimeError(f"{candidate}: timed out after {timeout_s}s")
            except Exception as exc:
                last_exc = exc

        self.last_error = str(last_exc) if last_exc else "Unknown OpenCode error"
        raise RuntimeError(self.last_error)

    def generate_json(
        self,
        prompt: str,
        schema: type[T] | None = None,
        fallback: Callable[[], Any] | None = None,
        timeout_s: int = OPENCODE_TIMEOUT_SECONDS,
    ) -> tuple[Any, str]:
        """Generate structured JSON via OpenCode free models, falling back deterministically."""
        try:
            raw, model_used = self.generate_text(prompt, timeout_s=timeout_s)
            payload = extract_json_payload(raw)
            if schema is not None:
                return schema.model_validate(payload), model_used
            return payload, model_used
        except Exception as exc:
            self.last_error = str(exc)
            if fallback is not None:
                return fallback(), "local-deterministic"
            raise


_provider_singleton: OpenCodeProvider | None = None


def get_opencode_provider() -> OpenCodeProvider:
    global _provider_singleton
    if _provider_singleton is None:
        _provider_singleton = OpenCodeProvider()
    return _provider_singleton
