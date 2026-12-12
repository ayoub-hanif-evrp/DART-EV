#!/usr/bin/env python3
"""Verify archive/dart-ev-v1/<commit>/ against manifest.json and live originals."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive",
        type=Path,
        default=None,
        help="Archive root (default: newest archive/dart-ev-v1/*)",
    )
    args = parser.parse_args()
    base = ROOT / "archive" / "dart-ev-v1"
    if args.archive:
        archive = args.archive
    else:
        candidates = sorted([p for p in base.glob("*") if p.is_dir()], key=lambda p: p.stat().st_mtime)
        if not candidates:
            print("FAIL: no archive/dart-ev-v1/<commit> found", file=sys.stderr)
            return 1
        archive = candidates[-1]

    man_path = archive / "manifest.json"
    if not man_path.is_file():
        print(f"FAIL: missing {man_path}", file=sys.stderr)
        return 1

    expected_manifest_sha = None
    sha_path = archive / "manifest.sha256"
    if sha_path.is_file():
        expected_manifest_sha = sha_path.read_text(encoding="utf-8").split()[0]

    got_man, man_n = sha256_file(man_path)
    if expected_manifest_sha and got_man != expected_manifest_sha:
        print(f"FAIL: manifest.json sha256 mismatch: {got_man} != {expected_manifest_sha}", file=sys.stderr)
        return 1

    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    files = manifest["files"]
    errors: list[str] = []
    checked = 0
    matched_originals = 0
    missing_originals = 0

    for rel, meta in sorted(files.items()):
        path = archive / rel
        if not path.is_file():
            errors.append(f"missing archive member: {rel}")
            continue
        digest, nbytes = sha256_file(path)
        if digest != meta["sha256"] or nbytes != meta["bytes"]:
            errors.append(
                f"archive hash/size mismatch: {rel} got {digest}/{nbytes} expected {meta['sha256']}/{meta['bytes']}"
            )
            continue
        checked += 1
        original = meta.get("original_path")
        if original:
            src = ROOT / original
            if src.is_file():
                s_digest, s_n = sha256_file(src)
                if s_digest != digest or s_n != nbytes:
                    errors.append(f"live original diverged from archive: {original}")
                else:
                    matched_originals += 1
            else:
                missing_originals += 1

    report = {
        "archive": str(archive.relative_to(ROOT)).replace("\\", "/"),
        "manifest_sha256": got_man,
        "manifest_bytes": man_n,
        "members_checked": checked,
        "members_declared": len(files),
        "matched_live_originals": matched_originals,
        "missing_live_originals": missing_originals,
        "errors": errors,
        "status": "PASS" if not errors and checked == len(files) else "FAIL",
    }
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
