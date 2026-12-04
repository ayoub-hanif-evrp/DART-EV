"""Verify and optionally extract local DART-EV evidence archives.

Resolves the archives root from $DART_EV_ARCHIVES or
%%LOCALAPPDATA%%/DART-EV-archives.  Never claims public availability.

Commands:
  list     show known ZIPs from results/verification/archives.json
  verify   rehash every recorded ZIP (and member manifests when present)
  extract  extract a named review-revision ZIP into a destination directory
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "results/verification/archives.json"


def archives_root():
    override = os.environ.get("DART_EV_ARCHIVES")
    if override:
        return Path(override)
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise SystemExit(
            "Set DART_EV_ARCHIVES to the archives root, or run on Windows with LOCALAPPDATA.")
    return Path(local) / "DART-EV-archives"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_receipt():
    return json.loads(RECEIPT.read_text(encoding="utf-8"))


def pre_final_base(receipt):
    """Resolve pre-final-release ZIP directory.

    Historical receipt key ``path_relative_to_localappdata`` is relative to
    LOCALAPPDATA (e.g. ``DART-EV-archives/pre-final-release-bd3f78e``).  When
    ``DART_EV_ARCHIVES`` overrides the archives root, use the leaf folder name
    under that root instead.
    """
    rel = receipt["path_relative_to_localappdata"]
    if os.environ.get("DART_EV_ARCHIVES"):
        return archives_root() / Path(rel).name
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise SystemExit("Set DART_EV_ARCHIVES or LOCALAPPDATA to locate pre-final archives.")
    return Path(local) / rel


def pre_final_paths(receipt):
    base = pre_final_base(receipt)
    return {
        "baseline-tree.zip": (base / "baseline-tree.zip", receipt["baseline_zip"]["sha256"]),
        "local-prior-raw-and-prompt.zip": (base / "local-prior-raw-and-prompt.zip",
                                          receipt["local_raw_zip"]["sha256"]),
        "final-release-raw.zip": (base / "final-release-raw.zip", receipt["new_raw_zip"]["sha256"]),
    }


def review_paths(receipt):
    block = receipt.get("review_revision_step9") or {}
    out = {}
    for name, meta in (block.get("zips") or {}).items():
        rel = meta["path_relative_to_archives_root"]
        out[name] = (archives_root() / rel, meta["sha256"], meta)
    return out


def verify_member_manifest(path):
    """Support Step 9 schema ({files:{...}}) and legacy flat path→meta maps."""
    errors = []
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "ARCHIVE_MANIFEST.json" not in names:
            return ["no ARCHIVE_MANIFEST.json (acceptable for baseline-tree.zip)"]
        manifest = json.loads(zf.read("ARCHIVE_MANIFEST.json"))
        if isinstance(manifest, dict) and "files" in manifest:
            entries = manifest["files"]
        elif isinstance(manifest, dict):
            entries = manifest
        else:
            return ["unrecognized ARCHIVE_MANIFEST.json schema"]
        for name, expected in entries.items():
            if name not in names:
                errors.append(f"missing {name}")
                continue
            data = zf.read(name)
            if len(data) != expected["bytes"]:
                errors.append(f"size {name}")
            if hashlib.sha256(data).hexdigest() != expected["sha256"]:
                errors.append(f"hash {name}")
    return errors


def cmd_list(_args):
    receipt = load_receipt()
    root = archives_root()
    print("archives_root", root)
    print("public_availability local-only (no Zenodo/DOI claimed by this script)")
    print("--- pre-final-release ---")
    for name, (path, expected) in pre_final_paths(receipt).items():
        status = "present" if path.is_file() else "MISSING"
        print(f"{name}: {status} ({path})")
    print("--- review-revision-step9 ---")
    for name, (path, expected, meta) in review_paths(receipt).items():
        status = "present" if path.is_file() else "MISSING"
        print(f"{name}: {status}; files={meta.get('files')} ({path})")


def cmd_verify(_args):
    receipt = load_receipt()
    errors = []
    for name, (path, expected) in pre_final_paths(receipt).items():
        if not path.is_file():
            errors.append(f"missing {name}")
            continue
        actual = sha256_file(path)
        if actual != expected:
            errors.append(f"hash mismatch {name}")
        else:
            print("ok zip", name)
        if name != "baseline-tree.zip":
            member_errors = verify_member_manifest(path)
            # baseline-tree has no ARCHIVE_MANIFEST; others should.
            if member_errors and "no ARCHIVE_MANIFEST" not in member_errors[0]:
                errors.extend(f"{name}: {e}" for e in member_errors[:5])
            elif not member_errors:
                print("ok members", name)
    for name, (path, expected, _meta) in review_paths(receipt).items():
        if not path.is_file():
            errors.append(f"missing {name}")
            continue
        if sha256_file(path) != expected:
            errors.append(f"hash mismatch {name}")
        else:
            print("ok zip", name)
        member_errors = verify_member_manifest(path)
        if member_errors:
            errors.extend(f"{name}: {e}" for e in member_errors[:5])
        else:
            print("ok members", name)
    if errors:
        print("FAILED", *errors, sep="\n ")
        return 1
    print("all recorded local archives verified")
    return 0


def cmd_extract(args):
    receipt = load_receipt()
    catalog = {**{k: (p, e, None) for k, (p, e) in pre_final_paths(receipt).items()},
               **review_paths(receipt)}
    if args.name not in catalog:
        raise SystemExit(f"unknown archive {args.name}; choose from {sorted(catalog)}")
    path, expected, _ = catalog[args.name]
    if not path.is_file():
        raise SystemExit(f"archive not found locally: {path}")
    if sha256_file(path) != expected:
        raise SystemExit(f"refusing extract: SHA-256 mismatch for {path}")
    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as zf:
        zf.extractall(dest)
    print("extracted", path.name, "->", dest)
    print("note: local-only evidence; redistribution subject to data licenses in docs/data_provenance.md")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("verify")
    extract = sub.add_parser("extract")
    extract.add_argument("name")
    extract.add_argument("dest")
    args = parser.parse_args(argv)
    if args.command == "list":
        return cmd_list(args) or 0
    if args.command == "verify":
        return cmd_verify(args)
    if args.command == "extract":
        return cmd_extract(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
