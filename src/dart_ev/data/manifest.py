"""Dataset manifests with SHA-256 provenance."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dart_ev.paths import manifests_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def manifest_path(name: str) -> Path:
    safe = name.replace("/", "_").replace("\\", "_")
    return manifests_dir() / f"{safe}.json"


def load_manifest(name: str) -> dict[str, Any] | None:
    p = manifest_path(name)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def save_manifest(
    name: str,
    *,
    url: str | None = None,
    license_info: str | None = None,
    files: list[dict[str, Any]] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    manifests_dir().mkdir(parents=True, exist_ok=True)
    body: dict[str, Any] = {
        "name": name,
        "updated_utc": utc_now(),
        "url": url,
        "license": license_info,
        "files": files or [],
    }
    if extra:
        body.update(extra)
    atomic_write_json(manifest_path(name), body)
    return body


def file_record(path: Path, *, role: str = "raw", upstream_checksum: str | None = None) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "path": str(path),
        "role": role,
        "bytes": path.stat().st_size if path.is_file() else None,
    }
    if path.is_file():
        rec["sha256"] = sha256_file(path)
    if upstream_checksum:
        rec["upstream_checksum"] = upstream_checksum
    return rec