from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.providers.opencode_provider import (
    OpenCodeProvider,
    extract_json_payload,
    strip_ansi,
)


class _Mini(BaseModel):
    ok: bool
    count: int


def test_strip_ansi_removes_escape_codes():
    raw = "\x1b[32m{\"ok\": true}\x1b[0m"
    assert strip_ansi(raw) == '{"ok": true}'


def test_extract_json_handles_fences_and_prose():
    raw = "Here you go:\n```json\n{\"ok\": true, \"count\": 3}\n```\nDone."
    assert extract_json_payload(raw) == {"ok": True, "count": 3}


def test_extract_json_handles_outer_braces():
    raw = "Model thought... {\"ok\": false, \"count\": 0} trailing text"
    assert extract_json_payload(raw) == {"ok": False, "count": 0}


def test_extract_json_rejects_garbage():
    with pytest.raises(ValueError):
        extract_json_payload("no json here at all")


def test_fallback_chain_tries_next_model_on_timeout():
    provider = OpenCodeProvider(active_model="opencode/deepseek-v4.1-flash-free")
    calls: list[str] = []

    def fake_run(cmd, **kwargs):
        model = cmd[cmd.index("-m") + 1]
        calls.append(model)
        if model == "opencode/deepseek-v4.1-flash-free":
            raise subprocess.TimeoutExpired(cmd, 5)
        return subprocess.CompletedProcess(cmd, 0, stdout='{"ok": true, "count": 7}', stderr="")

    with patch.object(provider, "refresh_exe", return_value="opencode.exe"), patch(
        "app.providers.opencode_provider.subprocess.run", side_effect=fake_run
    ):
        parsed, used = provider.generate_json("test", schema=_Mini, timeout_s=5)
        assert parsed.ok is True and parsed.count == 7
        assert used == "opencode/nemotron-3.5-lightning-free"
        assert calls[:2] == [
            "opencode/deepseek-v4.1-flash-free",
            "opencode/nemotron-3.5-lightning-free",
        ]


def test_generate_json_uses_local_fallback_when_all_fail():
    provider = OpenCodeProvider()
    with patch.object(provider, "refresh_exe", return_value=None):
        val, src = provider.generate_json("test", schema=_Mini, fallback=lambda: _Mini(ok=True, count=1))
        assert src == "local-deterministic"
        assert val.count == 1
