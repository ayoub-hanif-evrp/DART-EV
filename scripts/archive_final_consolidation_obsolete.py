"""Archive obsolete active-tree files before Package 3 removal."""

from __future__ import annotations

import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "results/verification/archives.json"

# Obsolete one-shot / superseded active-tree material. Compact evidence stays in git.
OBSOLETE = [
    "docs/review_revision_progress.md",
    "docs/review_action_matrix.md",
    "scripts/build_validated_claims.py",
    "scripts/freeze_package2_protocol.py",
    "scripts/freeze_benchmark_protocol.py",
    "scripts/benchmark_preflight.py",
    "scripts/menu_repricing_diagnostic.py",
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
    dest_dir = archives_root() / "final-consolidation-package3"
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
            "kind": "final_consolidation_package3_obsolete_archive",
            "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "reason": (
                "Superseded review ledgers and sealed one-shot freeze/diagnostic scripts "
                "removed from the active tree after archival. Compact scientific evidence retained."
            ),
            "files": members,
        }
        payload = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
        zf.writestr("ARCHIVE_MANIFEST.json", payload)
        members["ARCHIVE_MANIFEST.json"] = {"bytes": len(payload), "sha256": sha256(payload)}

    # Round-trip verify every member.
    with zipfile.ZipFile(zip_path, "r") as zf:
        for name, meta in members.items():
            got = zf.read(name)
            if sha256(got) != meta["sha256"] or len(got) != meta["bytes"]:
                raise SystemExit(f"archive verify failed: {name}")

    zip_bytes = zip_path.read_bytes()
    block = {
        "path_relative_to_archives_root": "final-consolidation-package3",
        "archives_root_default": "%LOCALAPPDATA%/DART-EV-archives (or $DART_EV_ARCHIVES)",
        "public_availability": "local-only; not uploaded; no DOI claimed",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "zips": {
            "obsolete-active-tree.zip": {
                "bytes": len(zip_bytes),
                "sha256": sha256(zip_bytes),
                "files": len(members),
                "uncompressed_bytes": sum(m["bytes"] for m in members.values()),
                "note": "Superseded review docs and one-shot freeze/diagnostic scripts",
                "source": "active tree before Package 3 removal",
                "verified_members": len(members),
                "path_relative_to_archives_root": "final-consolidation-package3/obsolete-active-tree.zip",
                "members": members,
            }
        },
    }
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    receipt["final_consolidation_package3"] = block
    RECEIPT.write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({
        "zip": str(zip_path),
        "bytes": len(zip_bytes),
        "sha256": block["zips"]["obsolete-active-tree.zip"]["sha256"],
        "members": len(members),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
