"""Deterministic UTF-8 JSON serialization with LF line endings."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def dumps_lf(payload) -> bytes:
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    return text.replace("\r\n", "\n").encode("utf-8")


def write_lf_json(path: Path, payload) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dumps_lf(payload)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_lf_normalized(path: Path) -> str:
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()
