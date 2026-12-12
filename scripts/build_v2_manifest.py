#!/usr/bin/env python3
"""Build SHA-256 manifest for results/v2 outputs (separate from historical release)."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "results" / "v2"
OUT = V2 / "verification" / "v2_manifest.json"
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
    if not V2.is_dir():
        print("FAIL: results/v2 missing", file=sys.stderr)
        return 1
    files = {}
    for path in sorted(V2.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if path.name in {"v2_manifest.json", "v2_manifest.sha256"}:
            continue
        digest, nbytes = sha256_file(path)
        files[rel] = {"bytes": nbytes, "sha256": digest}
    manifest = {
        "kind": "v2_outputs_manifest",
        "policy": "SHA-256 over raw file bytes",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(files),
        "files": files,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    digest, nbytes = sha256_file(OUT)
    (OUT.parent / "v2_manifest.sha256").write_text(f"{digest}  v2_manifest.json\n", encoding="utf-8")
    print(json.dumps({"manifest": str(OUT.relative_to(ROOT)).replace('\\', '/'),
                      "count": len(files), "manifest_sha256": digest}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
