from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _load_plugin_module(plugin_file: Path):
    spec = importlib.util.spec_from_file_location("memory_files_plugin_api_test_editor", plugin_file)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def app_and_mod(tmp_path, monkeypatch):
    home = tmp_path / ".hermes"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HERMES_HOME", str(home))

    plugin_file = Path(__file__).resolve().parents[1] / "dashboard" / "plugin_api.py"
    mod = _load_plugin_module(plugin_file)

    app = FastAPI()
    app.include_router(mod.router, prefix="/api/plugins/memory-files")
    return app, mod, home


def test_allowed_files_list_shape(app_and_mod):
    app, _mod, _home = app_and_mod
    client = TestClient(app)
    r = client.get("/api/plugins/memory-files/files")
    assert r.status_code == 200
    body = r.json()
    names = [f["name"] for f in body["files"]]
    assert set(names) == {"USER.md", "MEMORY.md"}


def test_read_and_write_roundtrip_with_revision(app_and_mod):
    app, _mod, _home = app_and_mod
    client = TestClient(app)

    r0 = client.get("/api/plugins/memory-files/files/USER.md")
    assert r0.status_code == 200
    rev0 = r0.json().get("revision")

    r1 = client.post("/api/plugins/memory-files/files/USER.md", json={"content": "hello", "revision": rev0})
    assert r1.status_code == 200
    rev1 = r1.json().get("revision")
    assert rev1

    r2 = client.get("/api/plugins/memory-files/files/USER.md")
    assert r2.status_code == 200
    assert r2.json()["content"] == "hello"


def test_revision_conflict_returns_409(app_and_mod):
    app, _mod, _home = app_and_mod
    client = TestClient(app)

    # first write
    a = client.post("/api/plugins/memory-files/files/MEMORY.md", json={"content": "a"})
    assert a.status_code == 200
    current = a.json()["revision"]

    # second write moves revision
    b = client.post("/api/plugins/memory-files/files/MEMORY.md", json={"content": "b", "revision": current})
    assert b.status_code == 200

    # stale revision now conflicts
    c = client.post("/api/plugins/memory-files/files/MEMORY.md", json={"content": "c", "revision": current})
    assert c.status_code == 409


def test_non_allowlisted_file_rejected(app_and_mod):
    app, _mod, _home = app_and_mod
    client = TestClient(app)
    r = client.get("/api/plugins/memory-files/files/NOT_ALLOWED.md")
    assert r.status_code == 400


def test_non_regular_file_rejected_on_read(app_and_mod):
    app, _mod, home = app_and_mod
    client = TestClient(app)

    # create a symlink at the allowlisted location
    target = home / "memories" / "MEMORY.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    real = home / "real_memory.md"
    real.write_text("x", encoding="utf-8")
    if target.exists() or target.is_symlink():
        target.unlink()
    target.symlink_to(real)

    r = client.get("/api/plugins/memory-files/files/MEMORY.md")
    assert r.status_code == 400


def test_standalone_section_sign_delimiter_lines_are_stripped_on_save(app_and_mod):
    app, _mod, _home = app_and_mod
    client = TestClient(app)

    r = client.post(
        "/api/plugins/memory-files/files/USER.md",
        json={"content": "alpha\n§\nbeta\n  §  \ngamma"},
    )
    assert r.status_code == 200

    out = client.get("/api/plugins/memory-files/files/USER.md")
    assert out.status_code == 200
    assert out.json()["content"] == "alpha\nbeta\ngamma"
