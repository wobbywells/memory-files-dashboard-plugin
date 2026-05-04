"""Memory Files dashboard plugin backend.

Mounted at /api/plugins/memory-files/ by the Hermes dashboard plugin loader.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from hermes_agent.hermes_constants import get_hermes_home

router = APIRouter()

# OpenRouter model-cache settings
CACHE_TTL_SECONDS = 24 * 60 * 60
PLUGIN_DATA_DIR = Path(get_hermes_home()) / "plugins" / "memory-files"
MODELS_JSON_PATH = PLUGIN_DATA_DIR / "openrouter_models.filtered.json"
MODELS_MD_PATH = PLUGIN_DATA_DIR / "openrouter_models.filtered.md"

_ALLOWED = {
    "USER.md": Path("memories/USER.md"),
    "SOUL.md": Path("SOUL.md"),
    "MEMORY.md": Path("memories/MEMORY.md"),
}


class SavePayload(BaseModel):
    content: str = ""


class RefreshPayload(BaseModel):
    write_markdown: bool = True


def _ensure_plugin_data_dir() -> Path:
    PLUGIN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return PLUGIN_DATA_DIR


def _resolve(name: str) -> Path:
    if name not in _ALLOWED:
        raise HTTPException(status_code=400, detail=f"File not allowed: {name}")
    return Path(get_hermes_home()) / _ALLOWED[name]


def _fetch_openrouter_models_user() -> dict:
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


def _apply_filters(models: list[dict]) -> list[dict]:
    filtered: list[dict] = []
    for m in models:
        arch = m.get("architecture") or {}
        in_mod = arch.get("input_modalities") or []
        out_mod = arch.get("output_modalities") or []
        pricing = m.get("pricing") or {}

        if "text" not in in_mod:
            continue
        if "text" not in out_mod:
            continue
        if not isinstance(m.get("context_length"), int) or m["context_length"] < 32000:
            continue
        if pricing.get("prompt") in (None, "") or pricing.get("completion") in (None, ""):
            continue

        filtered.append(m)

    filtered.sort(key=lambda x: (x.get("id") or ""))
    return filtered


def _read_cache() -> dict | None:
    if not MODELS_JSON_PATH.exists():
        return None
    try:
        return json.loads(MODELS_JSON_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def _cache_age_seconds(cache: dict) -> int:
    ts = int(cache.get("generated_at", 0))
    return max(0, int(time.time()) - ts)


def _is_cache_fresh(cache: dict) -> bool:
    return _cache_age_seconds(cache) < CACHE_TTL_SECONDS


def _write_markdown(payload: dict) -> None:
    lines = [
        "# OpenRouter Filtered Models",
        "",
        f"Generated: {payload.get('generated_at_iso')}",
        f"Count: {payload.get('count')}",
        "",
        "| id | name | context_length | prompt | completion |",
        "|---|---|---:|---:|---:|",
    ]
    for m in payload.get("models", []):
        pricing = m.get("pricing") or {}
        lines.append(
            f"| {m.get('id','')} | {m.get('name','')} | {m.get('context_length','')} | {pricing.get('prompt','')} | {pricing.get('completion','')} |"
        )
    MODELS_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_cache(payload: dict, write_markdown: bool = True) -> None:
    _ensure_plugin_data_dir()
    MODELS_JSON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if write_markdown:
        _write_markdown(payload)


def _refresh_models(write_markdown: bool = True) -> dict:
    source = _fetch_openrouter_models_user()
    raw_models = source.get("data", [])
    normalized = [_normalize_model(m) for m in raw_models if isinstance(m, dict)]
    filtered = _apply_filters(normalized)

    now = int(time.time())
    payload = {
        "generated_at": now,
        "generated_at_iso": datetime.fromtimestamp(now, timezone.utc).isoformat(),
        "ttl_seconds": CACHE_TTL_SECONDS,
        "source": "openrouter/models/user",
        "count": len(filtered),
        "models": filtered,
    }
    _write_cache(payload, write_markdown=write_markdown)
    return payload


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


@router.get("/models")
async def get_models():
    cache = _read_cache()
    if cache and _is_cache_fresh(cache):
        return {
            **cache,
            "served_from_cache": True,
            "cache_age_seconds": _cache_age_seconds(cache),
        }

    payload = _refresh_models(write_markdown=True)
    return {
        **payload,
        "served_from_cache": False,
        "cache_age_seconds": 0,
    }


@router.post("/models/refresh")
async def refresh_models(payload: RefreshPayload | None = None):
    write_markdown = True if payload is None else payload.write_markdown
    refreshed = _refresh_models(write_markdown=write_markdown)
    return {
        **refreshed,
        "served_from_cache": False,
        "cache_age_seconds": 0,
        "forced": True,
    }


@router.get("/models/status")
async def models_status():
    cache = _read_cache()
    exists = cache is not None
    age = _cache_age_seconds(cache) if cache else None
    now = int(time.time())
    next_refresh_at = None
    if cache:
        next_refresh_at = int(cache.get("generated_at", 0)) + CACHE_TTL_SECONDS

    return {
        "cache_exists": exists,
        "cache_age_seconds": age,
        "ttl_seconds": CACHE_TTL_SECONDS,
        "next_refresh_at": next_refresh_at,
        "next_refresh_in_seconds": None if next_refresh_at is None else max(0, next_refresh_at - now),
        "generated_at": None if not cache else cache.get("generated_at"),
        "generated_at_iso": None if not cache else cache.get("generated_at_iso"),
        "count": None if not cache else cache.get("count"),
    }


@router.get("/models/files")
async def models_files():
    _ensure_plugin_data_dir()
    return {
        "json_path": str(MODELS_JSON_PATH),
        "markdown_path": str(MODELS_MD_PATH),
        "json_exists": MODELS_JSON_PATH.exists(),
        "markdown_exists": MODELS_MD_PATH.exists(),
    }
