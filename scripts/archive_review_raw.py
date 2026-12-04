"""Archive unique review-campaign scratch into local ZIPs with member checksums.

Writes under %%LOCALAPPDATA%%/DART-EV-archives/review-revision-step9/ (or
$DART_EV_ARCHIVES/review-revision-step9).  Does NOT upload anywhere and does
NOT claim public availability.  Updates results/verification/archives.json
with ZIP-level SHA-256 receipts after verifying a round-trip extract.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "results/verification/archives.json"

BUNDLES = (
    {
        "name": "menu-diagnostic-raw.zip",
        "source": ROOT / "tmp/menu-diagnostic",
        "required": True,
        "note": "Step 5 SUMO diagnostic raw trees (4 controls + 8 probes)",
    },
    {
        "name": "step8-physical-raw.zip",
        "source": ROOT / "tmp/step8-physical",
        "required": True,
        "note": "Step 8 both-rank/deadline panel raw trees (12 controls + 36 probes)",
    },
    {
        "name": "fair-campaign-scratch.zip",
        "source": ROOT / "tmp/fair_campaign",
        "required": False,
        "note": "Step 7 per-job JSON checkpoints (compact deposit already in results/)",
    },
    {
        "name": "decisive-fresh-scratch.zip",
        "source": ROOT / "tmp/decisive_fresh",
        "required": False,
        "note": "Fresh-process worker checkpoints (compact deposit already in results/)",
    },
)


def archives_root():
    override = os.environ.get("DART_EV_ARCHIVES")
    if override:
        return Path(override)
    return Path(os.environ["LOCALAPPDATA"]) / "DART-EV-archives"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def member_entries(source):
    entries = {}
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        data = path.read_bytes()
        entries[rel] = {"bytes": len(data), "sha256": sha256_bytes(data)}
    return entries


def write_zip(destination, source, note):
    entries = member_entries(source)
    if not entries:
        raise ValueError(f"no files under {source}")
    manifest = {
        "schema": 1,
        "source": source.relative_to(ROOT).as_posix() if source.is_relative_to(ROOT) else str(source),
        "note": note,
        "files": entries,
        "count": len(entries),
        "uncompressed_bytes": sum(v["bytes"] for v in entries.values()),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, meta in entries.items():
            zf.write(source / rel, arcname=rel)
        zf.writestr("ARCHIVE_MANIFEST.json",
                    json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return {
        "bytes": destination.stat().st_size,
        "sha256": sha256_file(destination),
        "files": len(entries),
        "uncompressed_bytes": manifest["uncompressed_bytes"],
        "note": note,
        "source": manifest["source"],
    }


def verify_zip(path):
    """Extract to a temp dir and rehash every member against ARCHIVE_MANIFEST."""
    with zipfile.ZipFile(path) as zf:
        manifest = json.loads(zf.read("ARCHIVE_MANIFEST.json"))
        with tempfile.TemporaryDirectory(prefix="dart-ev-archive-check-") as tmp:
            root = Path(tmp)
            zf.extractall(root)
            errors = []
            for name, expected in manifest["files"].items():
                member = root / name
                if not member.is_file():
                    errors.append(f"missing member {name}")
                    continue
                data = member.read_bytes()
                if len(data) != expected["bytes"]:
                    errors.append(f"size drift {name}")
                if sha256_bytes(data) != expected["sha256"]:
                    errors.append(f"hash drift {name}")
            # Ensure no unexpected payload files beyond manifest + the manifest itself.
            found = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
            unexpected = found - set(manifest["files"]) - {"ARCHIVE_MANIFEST.json"}
            if unexpected:
                errors.append(f"unexpected members: {sorted(unexpected)[:5]}")
    return errors, manifest


def main():
    root = archives_root() / "review-revision-step9"
    root.mkdir(parents=True, exist_ok=True)
    review = {}
    for bundle in BUNDLES:
        source = bundle["source"]
        if not source.is_dir():
            if bundle["required"]:
                raise FileNotFoundError(f"required raw tree missing: {source}")
            print("skip missing optional", source)
            continue
        dest = root / bundle["name"]
        print("archiving", source, "->", dest)
        meta = write_zip(dest, source, bundle["note"])
        errors, manifest = verify_zip(dest)
        if errors:
            raise ValueError(f"verify failed for {dest}: {errors[:5]}")
        meta["verified_members"] = manifest["count"]
        meta["path_relative_to_archives_root"] = (
            f"review-revision-step9/{bundle['name']}")
        review[bundle["name"]] = meta
        print(" verified", meta["files"], "members,", meta["bytes"], "bytes")

    receipt = json.loads(RECEIPT.read_text(encoding="utf-8")) if RECEIPT.is_file() else {}
    receipt["review_revision_step9"] = {
        "path_relative_to_archives_root": "review-revision-step9",
        "archives_root_default": "%LOCALAPPDATA%/DART-EV-archives (or $DART_EV_ARCHIVES)",
        "public_availability": "local-only; not uploaded; no DOI claimed",
        "zips": review,
    }
    RECEIPT.write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    print("updated", RECEIPT)
    print(json.dumps({"archived": list(review), "root": str(root)}, indent=1))


if __name__ == "__main__":
    main()
