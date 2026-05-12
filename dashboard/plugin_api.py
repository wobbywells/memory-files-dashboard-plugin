"""Memory Files dashboard plugin backend.

Mounted at /api/plugins/memory-files/ by the Hermes dashboard plugin loader.
Allows editing USER.md and MEMORY.md only.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

try:
    from hermes_agent.hermes_constants import get_hermes_home
except Exception:  # standalone plugin/testing fallback
    def get_hermes_home() -> str:
        return os.getenv("HERMES_HOME", str(Path.home() / ".hermes"))

router = APIRouter()

_ALLOWED = {
    "USER.md": Path("memories/USER.md"),
    "MEMORY.md": Path("memories/MEMORY.md"),
}
_MAX_FILE_BYTES = 2 * 1024 * 1024


class SavePayload(BaseModel):
    content: str = ""
    revision: str | None = None


def _resolve(name: str) -> Path:
    if name not in _ALLOWED:
        raise HTTPException(status_code=400, detail=f"File not allowed: {name}")
    candidate = (Path(get_hermes_home()) / _ALLOWED[name]).absolute()
    allowed = {str((Path(get_hermes_home()) / rel).absolute()) for rel in _ALLOWED.values()}
    if str(candidate) not in allowed:
        raise HTTPException(status_code=403, detail="Resolved path is outside allowlist")
    return candidate


def _is_regular_file(path: Path) -> bool:
    return path.exists() and path.is_file() and not path.is_symlink()


def _file_revision(path: Path) -> str | None:
    if not _is_regular_file(path):
        return None
    st = path.stat()
    return f"{int(st.st_mtime_ns)}:{st.st_size}"


def _sanitize_visible_memory_text(content: str) -> str:
    """Keep memory files human-readable: strip standalone section-sign delimiter lines."""
    out_lines = []
    for line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.strip() == "§":
            continue
        out_lines.append(line)
    return "\n".join(out_lines)


def _atomic_write_text(path: Path, content: str) -> None:
    content = _sanitize_visible_memory_text(content)
    raw = content.encode("utf-8")
    if len(raw) > _MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds max size (2MB)")

    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", delete=False, dir=str(path.parent), prefix=".tmp-memory-files-") as tmp:
        tmp.write(raw)
        tmp.flush()
        os.fsync(tmp.fileno())
        temp_name = tmp.name
    Path(temp_name).replace(path)


@router.get("/files")
async def list_files():
    files = []
    for name in _ALLOWED:
        p = _resolve(name)
        files.append(
            {
                "name": name,
                "path": str(p),
                "exists": p.exists(),
                "regular_file": _is_regular_file(p),
                "revision": _file_revision(p),
            }
        )
    return {"files": files}


@router.get("/files/{name}")
async def read_file(name: str):
    path = _resolve(name)
    if not path.exists():
        return {"name": name, "path": str(path), "content": "", "exists": False, "revision": None}
    if not _is_regular_file(path):
        raise HTTPException(status_code=400, detail="Target is not a regular file")
    if path.stat().st_size > _MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds max size (2MB)")
    return {
        "name": name,
        "path": str(path),
        "content": path.read_text(encoding="utf-8"),
        "exists": True,
        "revision": _file_revision(path),
    }


@router.post("/files/{name}")
async def write_file(name: str, payload: SavePayload):
    path = _resolve(name)
    current_revision = _file_revision(path)
    if payload.revision is not None and current_revision is not None and payload.revision != current_revision:
        raise HTTPException(status_code=409, detail="File changed externally; reload and retry")

    _atomic_write_text(path, payload.content)
    return {
        "name": name,
        "status": "saved",
        "path": str(path),
        "revision": _file_revision(path),
    }
