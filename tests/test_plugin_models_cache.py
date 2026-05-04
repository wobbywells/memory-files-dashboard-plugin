from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _load_plugin_module(plugin_file: Path):
    spec = importlib.util.spec_from_file_location("memory_files_plugin_api_test", plugin_file)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def app_and_mod(tmp_path, monkeypatch):
    # Isolated Hermes home
    home = tmp_path / ".hermes"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HERMES_HOME", str(home))

    plugin_file = Path(__file__).resolve().parents[1] / "dashboard" / "plugin_api.py"
    mod = _load_plugin_module(plugin_file)

    app = FastAPI()
    app.include_router(mod.router, prefix="/api/plugins/memory-files")
    return app, mod, home


def test_missing_token_returns_error(app_and_mod, monkeypatch):
    app, _mod, _home = app_and_mod
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    client = TestClient(app)
    r = client.get("/api/plugins/memory-files/models")
    assert r.status_code == 500
    assert "OPENROUTER_API_KEY" in r.text


def test_fresh_cache_served_without_network(app_and_mod, monkeypatch):
    app, mod, _home = app_and_mod

    now = int(time.time())
    cache = {
        "generated_at": now,
        "generated_at_iso": "2026-05-04T00:00:00+00:00",
        "ttl_seconds": mod.CACHE_TTL_SECONDS,
        "source": "openrouter/models/user",
        "count": 1,
        "models": [{"id": "x", "name": "x", "context_length": 32768, "pricing": {"prompt": "1", "completion": "2"}, "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}, "supported_parameters": [], "top_provider": {"max_completion_tokens": 4096}}],
    }

    mod._ensure_plugin_data_dir()
    mod.MODELS_JSON_PATH.write_text(json.dumps(cache), encoding="utf-8")

    called = {"v": False}

    def _boom():
        called["v"] = True
        raise AssertionError("network should not be called for fresh cache")

    monkeypatch.setattr(mod, "_fetch_openrouter_models_user", _boom)

    client = TestClient(app)
    r = client.get("/api/plugins/memory-files/models")
    assert r.status_code == 200
    body = r.json()
    assert body["served_from_cache"] is True
    assert body["count"] == 1
    assert called["v"] is False


def test_stale_cache_refreshes_and_writes_files(app_and_mod, monkeypatch):
    app, mod, _home = app_and_mod

    old = int(time.time()) - (mod.CACHE_TTL_SECONDS + 10)
    stale = {
        "generated_at": old,
        "generated_at_iso": "2020-01-01T00:00:00+00:00",
        "ttl_seconds": mod.CACHE_TTL_SECONDS,
        "source": "openrouter/models/user",
        "count": 0,
        "models": [],
    }
    mod._ensure_plugin_data_dir()
    mod.MODELS_JSON_PATH.write_text(json.dumps(stale), encoding="utf-8")

    def _fake_fetch():
        return {
            "data": [
                {
                    "id": "good/model",
                    "name": "Good Model",
                    "context_length": 64000,
                    "pricing": {"prompt": "0.1", "completion": "0.2"},
                    "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                    "supported_parameters": ["temperature"],
                    "top_provider": {"max_completion_tokens": 8192},
                }
            ]
        }

    monkeypatch.setattr(mod, "_fetch_openrouter_models_user", _fake_fetch)

    client = TestClient(app)
    r = client.get("/api/plugins/memory-files/models")
    assert r.status_code == 200
    body = r.json()
    assert body["served_from_cache"] is False
    assert body["count"] == 1
    assert mod.MODELS_JSON_PATH.exists()
    assert mod.MODELS_MD_PATH.exists()


def test_force_refresh_bypasses_ttl(app_and_mod, monkeypatch):
    app, mod, _home = app_and_mod

    now = int(time.time())
    cache = {
        "generated_at": now,
        "generated_at_iso": "2026-05-04T00:00:00+00:00",
        "ttl_seconds": mod.CACHE_TTL_SECONDS,
        "source": "openrouter/models/user",
        "count": 1,
        "models": [{"id": "old/model", "name": "Old", "context_length": 32768, "pricing": {"prompt": "1", "completion": "1"}, "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}, "supported_parameters": [], "top_provider": {"max_completion_tokens": 1024}}],
    }

    mod._ensure_plugin_data_dir()
    mod.MODELS_JSON_PATH.write_text(json.dumps(cache), encoding="utf-8")

    def _fake_fetch():
        return {
            "data": [
                {
                    "id": "new/model",
                    "name": "New",
                    "context_length": 65536,
                    "pricing": {"prompt": "0.2", "completion": "0.3"},
                    "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                    "supported_parameters": [],
                    "top_provider": {"max_completion_tokens": 4096},
                }
            ]
        }

    monkeypatch.setattr(mod, "_fetch_openrouter_models_user", _fake_fetch)

    client = TestClient(app)
    r = client.post("/api/plugins/memory-files/models/refresh", json={"write_markdown": True})
    assert r.status_code == 200
    body = r.json()
    assert body["forced"] is True
    assert body["count"] == 1
    assert body["models"][0]["id"] == "new/model"
