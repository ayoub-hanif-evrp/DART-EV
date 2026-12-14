#!/usr/bin/env python3
"""Report ARCHIVE_INTEGRITY and LIVE_DIVERGENCE separately (flagship Phase 0.4).

Does not alter the sealed archive. Wraps the same hash rules as
``verify_dart_ev_v1_archive.py`` but splits statuses so intentional live
evolution is not conflated with sealed-byte corruption.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive" / "dart-ev-v1" / "8ab156a"
EXPECTED_MANIFEST_SHA = "f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164"


def sha256_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest(), path.stat().st_size


def main():
    man_path = ARCHIVE / "manifest.json"
    got_man, man_n = sha256_file(man_path)
    if got_man != EXPECTED_MANIFEST_SHA:
        report = {
            "ARCHIVE_INTEGRITY": "FAIL",
            "LIVE_DIVERGENCE": "NOT_EVALUATED",
            "errors": [f"manifest.json sha256 mismatch: {got_man}"],
        }
        print(json.dumps(report, indent=2))
        return 1
    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    member_errors = []
    live_divergences = []
    checked = 0
    for rel, meta in sorted(manifest["files"].items()):
        path = ARCHIVE / rel
        if not path.is_file():
            member_errors.append(f"missing: {rel}")
            continue
        digest, nbytes = sha256_file(path)
        if digest != meta["sha256"] or nbytes != meta["bytes"]:
            member_errors.append(
                f"member mismatch: {rel} got {digest}/{nbytes} expected {meta['sha256']}/{meta['bytes']}"
            )
            continue
        checked += 1
        original = meta.get("original_path")
        if original:
            src = ROOT / original
            if src.is_file():
                s_digest, s_n = sha256_file(src)
                if s_digest != digest or s_n != nbytes:
                    live_divergences.append(original)
    report = {
        "archive": "archive/dart-ev-v1/8ab156a",
        "manifest_sha256": got_man,
        "members_checked": checked,
        "members_declared": len(manifest["files"]),
        "ARCHIVE_INTEGRITY": "PASS" if not member_errors and checked == len(manifest["files"]) else "FAIL",
        "LIVE_DIVERGENCE": "PRESENT" if live_divergences else "NONE",
        "live_diverged_paths": live_divergences,
        "member_errors": member_errors,
        "note": (
            "LIVE_DIVERGENCE is informational when evolved files (manuscript, prompts, "
            "gitattributes) intentionally differ from the STEP 00 freeze snapshot."
        ),
    }
    print(json.dumps(report, indent=2))
    return 0 if report["ARCHIVE_INTEGRITY"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
