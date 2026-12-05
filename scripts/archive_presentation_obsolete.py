"""Archive obsolete presentation leftovers before removal from the active tree."""

from __future__ import annotations

import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "results/verification/archives.json"

OBSOLETE = [
    "results/verification/visual_review.json",
    "results/verification/visual_review_step10.json",
]


def archives_root() -> Path:
    override = os.environ.get("DART_EV_ARCHIVES")
    if override:
        return Path(override)
    local = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(local) / "DART-EV-archives"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    dest_dir = archives_root() / "presentation-final-cleanup"
    dest_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dest_dir / "obsolete-active-tree.zip"
    members = {}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in OBSOLETE:
            path = ROOT / rel
            if not path.is_file():
                raise SystemExit(f"missing obsolete path: {rel}")
            data = path.read_bytes()
            members[rel] = {"bytes": len(data), "sha256": sha256(data)}
            zf.writestr(rel, data)
        manifest = {
            "schema": 1,
            "kind": "presentation_final_obsolete_archive",
            "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "reason": (
                "Superseded visual-review receipts and unused incremental.plots "
                "module removed after presentation redesign. Compact evidence retained."
            ),
            "files": members,
        }
        payload = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
        zf.writestr("ARCHIVE_MANIFEST.json", payload)
        members["ARCHIVE_MANIFEST.json"] = {"bytes": len(payload), "sha256": sha256(payload)}

    with zipfile.ZipFile(zip_path, "r") as zf:
        for name, meta in members.items():
            got = zf.read(name)
            if sha256(got) != meta["sha256"] or len(got) != meta["bytes"]:
                raise SystemExit(f"archive verify failed: {name}")

    zip_bytes = zip_path.read_bytes()
    block = {
        "path_relative_to_archives_root": "presentation-final-cleanup",
        "archives_root_default": "%LOCALAPPDATA%/DART-EV-archives (or $DART_EV_ARCHIVES)",
        "public_availability": "local-only; not uploaded; no DOI claimed",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "zips": {
            "obsolete-active-tree.zip": {
                "bytes": len(zip_bytes),
                "sha256": sha256(zip_bytes),
                "members": members,
            }
        },
    }
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8")) if RECEIPT.is_file() else {}
    receipt["presentation_final_cleanup"] = block
    RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for rel in OBSOLETE:
        (ROOT / rel).unlink()
    print(json.dumps({"archived": list(OBSOLETE), "zip": str(zip_path), "sha256": block["zips"]["obsolete-active-tree.zip"]["sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
