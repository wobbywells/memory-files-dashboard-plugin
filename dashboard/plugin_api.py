"""Memory Files dashboard plugin skeleton backend.

Mounted at /api/plugins/memory-files/ by the Hermes dashboard plugin loader.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from hermes_agent.hermes_constants import get_hermes_home

router = APIRouter()

# OpenRouter model-cache settings (Task 1)
CACHE_TTL_SECONDS = 24 * 60 * 60
PLUGIN_DATA_DIR = Path(get_hermes_home()) / "plugins" / "memory-files"
MODELS_JSON_PATH = PLUGIN_DATA_DIR / "openrouter_models.filtered.json"
MODELS_MD_PATH = PLUGIN_DATA_DIR / "openrouter_models.filtered.md"


def _ensure_plugin_data_dir() -> Path:
    """Ensure plugin data directory exists and return it."""
    PLUGIN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return PLUGIN_DATA_DIR


_ALLOWED = {
    "USER.md": Path("memories/USER.md"),
    "SOUL.md": Path("SOUL.md"),
    "MEMORY.md": Path("memories/MEMORY.md"),
}


class SavePayload(BaseModel):
    content: str = ""


def _resolve(name: str) -> Path:
    if name not in _ALLOWED:
        raise HTTPException(status_code=400, detail=f"File not allowed: {name}")
    return Path(get_hermes_home()) / _ALLOWED[name]


@router.get("/files")
async def list_files():
    return {"files": list(_ALLOWED.keys())}


@router.get("/files/{name}")
async def read_file(name: str):
    path = _resolve(name)
    if not path.exists():
        return {"name": name, "content": ""}
    return {"name": name, "content": path.read_text(encoding="utf-8")}


@router.post("/files/{name}")
async def write_file(name: str, payload: SavePayload):
    path = _resolve(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload.content, encoding="utf-8")
    return {"name": name, "status": "saved"}
