"""Archive superseded active-tree files into a verified local ZIP before removal.

Usage:
  python scripts/archive_obsolete.py NAME "REASON" PATH [PATH ...]

Each PATH is read from the working tree, or from git HEAD when it has already
been removed with ``git rm``. The ZIP is written to
``$DART_EV_ARCHIVES/NAME/obsolete-active-tree.zip`` (default archives root
``%LOCALAPPDATA%/DART-EV-archives``), every member is read back and checked,
and the receipt block ``NAME`` (dashes become underscores) is written to
``results/verification/archives.json``. Working-tree files are then deleted.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "results/verification/archives.json"


def archives_root() -> Path:
    override = os.environ.get("DART_EV_ARCHIVES")
    if override:
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "DART-EV-archives"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def content(rel: str) -> bytes:
    path = ROOT / rel
    if path.is_file():
        return path.read_bytes()
    return subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, check=True, capture_output=True).stdout


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        raise SystemExit(__doc__)
    name, reason, paths = argv[0], argv[1], argv[2:]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True,
                          text=True).stdout.strip()
    sealed = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    dest = archives_root() / name
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = dest / "obsolete-active-tree.zip"
    members = {}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in paths:
            data = content(rel)
            members[rel] = {"bytes": len(data), "sha256": sha256(data)}
            zf.writestr(rel, data)
        manifest = {"schema": 1, "kind": f"{name}_obsolete_archive", "sealed_utc": sealed,
                    "source_head": head, "reason": reason, "files": members}
        payload = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
        zf.writestr("ARCHIVE_MANIFEST.json", payload)
        members["ARCHIVE_MANIFEST.json"] = {"bytes": len(payload), "sha256": sha256(payload)}
    with zipfile.ZipFile(zip_path) as zf:
        for rel, meta in members.items():
            data = zf.read(rel)
            if len(data) != meta["bytes"] or sha256(data) != meta["sha256"]:
                raise SystemExit(f"archive verify failed: {rel}")
    zip_bytes = zip_path.read_bytes()
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    receipt[name.replace("-", "_")] = {
        "path_relative_to_archives_root": name,
        "archives_root_default": "%LOCALAPPDATA%/DART-EV-archives (or $DART_EV_ARCHIVES)",
        "public_availability": "local-only; not uploaded; no DOI claimed",
        "sealed_utc": sealed,
        "source_head": head,
        "reason": reason,
        "zips": {"obsolete-active-tree.zip": {
            "bytes": len(zip_bytes), "sha256": sha256(zip_bytes), "files": len(members),
            "uncompressed_bytes": sum(m["bytes"] for m in members.values()),
            "verified_members": len(members),
            "path_relative_to_archives_root": f"{name}/obsolete-active-tree.zip",
            "members": members,
        }},
    }
    RECEIPT.write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    for rel in paths:
        if (ROOT / rel).is_file():
            (ROOT / rel).unlink()
    print(json.dumps({"zip": str(zip_path), "bytes": len(zip_bytes), "sha256": sha256(zip_bytes),
                      "members": len(members)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
