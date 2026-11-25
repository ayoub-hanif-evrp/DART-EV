"""Atomic file writes and resume markers."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp)
    try:
        tmp_path.write_bytes(data)
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    atomic_write_bytes(path, text.encode(encoding))


def atomic_write_json(path: Path, obj: Any, indent: int = 2) -> None:
    atomic_write_text(path, json.dumps(obj, indent=indent, default=str) + "\n")


def write_success_marker(path: Path, payload: dict[str, Any] | None = None) -> None:
    marker = path.with_suffix(path.suffix + ".done.json")
    body = {"status": "ok", "artifact": str(path), **(payload or {})}
    atomic_write_json(marker, body)


def read_success_marker(path: Path) -> dict[str, Any] | None:
    marker = path.with_suffix(path.suffix + ".done.json")
    if not marker.is_file():
        return None
    return json.loads(marker.read_text(encoding="utf-8"))


def is_complete(path: Path) -> bool:
    return path.is_file() and read_success_marker(path) is not None