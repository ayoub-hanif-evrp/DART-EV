#!/usr/bin/env python3
"""Verify results/v2/verification/v2_manifest.json against current files."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "results" / "v2" / "verification" / "v2_manifest.json"
SHA = ROOT / "results" / "v2" / "verification" / "v2_manifest.sha256"
CHUNK = 1024 * 1024


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def main() -> int:
    if not MANIFEST.is_file():
        print("FAIL: missing v2 manifest", file=sys.stderr)
        return 1
    if SHA.is_file():
        expected = SHA.read_text(encoding="utf-8").split()[0]
        got, _ = sha256_file(MANIFEST)
        if got != expected:
            print(f"FAIL: manifest sha mismatch {got} != {expected}", file=sys.stderr)
            return 1
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    errors = []
    for rel, meta in data["files"].items():
        path = ROOT / rel
        if not path.is_file():
            errors.append(f"missing {rel}")
            continue
        digest, nbytes = sha256_file(path)
        if digest != meta["sha256"] or nbytes != meta["bytes"]:
            errors.append(f"mismatch {rel}")
    report = {
        "status": "PASS" if not errors else "FAIL",
        "checked": len(data["files"]),
        "errors": errors,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
