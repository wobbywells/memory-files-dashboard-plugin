"""Memory Files dashboard plugin skeleton backend.

Mounted at /api/plugins/memory-files/ by the Hermes dashboard plugin loader.
"""

from __future__ import annotations

import os
from pathlib import Path

import requests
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


def _fetch_openrouter_models_user() -> dict:
    """Fetch user-filtered models from OpenRouter.

    Endpoint: GET https://openrouter.ai/api/v1/models/user
    """
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="Missing OPENROUTER_API_KEY in environment for OpenRouter model fetch.",
        )

    url = "https://openrouter.ai/api/v1/models/user"
    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        response = requests.get(url, headers=headers, timeout=20)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"OpenRouter request failed: {exc}") from exc

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"OpenRouter returned status {response.status_code}: {response.text[:500]}",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="OpenRouter returned non-JSON response") from exc

    data = payload.get("data")
    if not isinstance(data, list):
        raise HTTPException(status_code=502, detail="OpenRouter payload missing `data` list")

    return payload


def _normalize_model(model: dict) -> dict:
    """Normalize model payload to fields used by plugin UI/cache."""
    pricing = model.get("pricing") or {}
    architecture = model.get("architecture") or {}
    top_provider = model.get("top_provider") or {}

    return {
        "id": model.get("id"),
        "name": model.get("name") or model.get("id"),
        "context_length": model.get("context_length"),
        "pricing": {
            "prompt": pricing.get("prompt"),
            "completion": pricing.get("completion"),
        },
        "architecture": {
            "input_modalities": architecture.get("input_modalities") or [],
            "output_modalities": architecture.get("output_modalities") or [],
        },
        "supported_parameters": model.get("supported_parameters") or [],
        "top_provider": {
            "max_completion_tokens": top_provider.get("max_completion_tokens"),
        },
    }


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
