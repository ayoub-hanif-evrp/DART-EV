"""Canonical deposit integrity for the release package (review step 3).

The deposit manifest (results/verification/release_manifest.json) hashes
canonical bytes, never raw working-tree bytes:

- text payloads (``.json``, ``.md``, ``.tex``, ``.csv``, ``.bib``, ``.txt``,
  ``.yaml``, ``.yml``) are decoded as UTF-8 and normalized to LF line
  endings before hashing;
- binary payloads (``.png``, ``.pdf``, ``.gz``, everything else) are hashed
  raw.

Committed git blobs already satisfy this policy (``.gitattributes`` pins
``eol=lf`` under ``results/``), so a canonical hash equals the committed
blob hash on every platform.  Raw-byte hashing instead depended on which
generator last rewrote a file on which OS: several Windows generators emit
CRLF, which is exactly how the deposit manifest came to store Windows CRLF
hashes that no fresh LF checkout could reproduce (public CI failure at
``f28118d``: ``package checksum mismatch:
results/source/comparator_verification.json``).

This module is the single implementation used by the manifest builder,
``release_publication.reproduce`` and ``scripts/verify_final_release.py``;
the checks below are data checks, independent of the publication
summarizer.
"""

import hashlib
import json
from pathlib import Path
from statistics import median

POLICY = (
    "sha256 over canonical bytes: UTF-8 text normalized to LF line endings; "
    "binary payloads hashed raw. 'bytes' is the canonical byte count."
)
TEXT_SUFFIXES = {".json", ".md", ".tex", ".csv", ".bib", ".txt", ".yaml", ".yml"}
MANIFEST_NAME = "results/verification/release_manifest.json"


def is_text(name):
    return Path(name).suffix.lower() in TEXT_SUFFIXES


def canonical_bytes(name, data):
    """Canonical form of one deposited payload."""
    if not is_text(name):
        return bytes(data)
    text = bytes(data).decode("utf-8")  # corrupt text raises: fail fast
    return text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")


def digest(name, data):
    return hashlib.sha256(canonical_bytes(name, data)).hexdigest()


def file_entry(root, name):
    data = (Path(root) / name).read_bytes()
    canonical = canonical_bytes(name, data)
    return {"bytes": len(canonical), "sha256": hashlib.sha256(canonical).hexdigest()}


def files_equal(left, right):
    """Platform-robust equality of two deposited artifacts."""
    a, b = Path(left), Path(right)
    if is_text(left) or is_text(right):
        return canonical_bytes(left, a.read_bytes()) == canonical_bytes(right, b.read_bytes())
    return a.read_bytes() == b.read_bytes()


def load_manifest(root):
    path = Path(root) / MANIFEST_NAME
    return json.loads(path.read_text(encoding="utf-8"))


def verify_manifest(root, manifest):
    """Errors for every manifest entry; empty list means the deposit is intact."""
    root = Path(root)
    errors = []
    files = manifest.get("files", {})
    if MANIFEST_NAME in files:
        errors.append("manifest hashes itself")
    for name, expected in sorted(files.items()):
        path = root / name
        if not path.is_file():
            errors.append(f"missing deposited file: {name}")
            continue
        actual = file_entry(root, name)
        if actual["sha256"] != expected.get("sha256"):
            errors.append(f"canonical checksum mismatch: {name}")
        elif actual["bytes"] != expected.get("bytes"):
            errors.append(f"canonical size mismatch: {name}")
    return errors


def deposit_candidates(root):
    """Files on disk that belong to deposited categories (POSIX names)."""
    root = Path(root)
    found = set()
    for pattern in ("results/source/**/*.json", "results/source/**/*.tex",
                    "results/source/**/*.csv", "results/source/**/*.gz",
                    "results/figures/**/*.png", "results/figures/**/*.md",
                    "results/tables/**/*.md", "results/verification/*.json"):
        for path in root.glob(pattern):
            if path.is_file():
                found.add(path.relative_to(root).as_posix())
    for name in ("results/RESULTS.md", "configs/decisive_manifest.json",
                 "configs/decisive_amendment_01.json", "paper/MANUSCRIPT.tex",
                 "paper/MANUSCRIPT.pdf", "paper/references.bib"):
        if (root / name).is_file():
            found.add(name)
    found.discard(MANIFEST_NAME)
    return found


def unexpected_files(root, covered):
    """Deposited-category files the manifest does not cover (must be empty)."""
    return sorted(deposit_candidates(root) - set(covered))


def check_fresh_product(payload, sequences=8, repeats=5, expected_methods=3):
    """Strict Cartesian-product and witness accounting for fresh-process rows.

    Returns (errors, report).  Witness replays are counted in three disjoint
    classes; a null (not-applicable / no-witness) row is never counted as an
    executed replay.
    """
    errors = []
    workers = payload.get("workers", [])
    rows = payload.get("rows", [])
    keys = [(w.get("sequence"), w.get("repeat"), w.get("method")) for w in workers]
    if len(keys) != len(set(keys)):
        errors.append("duplicate fresh worker key (sequence, repeat, method)")
    methods = sorted({m for _, _, m in keys if m is not None})
    if len(methods) != expected_methods:
        errors.append(f"expected {expected_methods} methods, found {len(methods)}")
    expected = {(s, r, m) for s in range(sequences) for r in range(repeats) for m in methods}
    if set(keys) != expected:
        missing = sorted(expected - set(keys))[:5]
        extra = sorted(set(keys) - expected)[:5]
        errors.append(f"fresh worker product incomplete: missing={missing} extra={extra}")
    counts = {"executed_ok": 0, "failed": 0, "not_applicable": 0}
    signatures = {}
    for row in rows:
        value = row.get("witness_replay_ok")
        if value is True:
            counts["executed_ok"] += 1
        elif value is False:
            counts["failed"] += 1
        elif value is None:
            counts["not_applicable"] += 1
        else:
            errors.append("witness_replay_ok is not tri-state (true/false/null)")
            break
        cell = (row.get("sequence"), row.get("repeat"), row.get("phase"))
        sig = row.get("rows_signature", {})
        signatures.setdefault(cell, set()).add((sig.get("thresholds"), sig.get("witnesses")))
    mismatch_cells = sum(1 for v in signatures.values() if len(v) != 1)
    report = {"workers": len(keys), "methods": methods, "rows": len(rows),
              "witness_replays": counts, "signature_mismatch_cells": mismatch_cells,
              "peak_rss_mib_max": max((w["peak_rss_mib"] for w in workers
                                       if w.get("peak_rss_mib") is not None), default=None)}
    if counts["failed"]:
        errors.append(f"{counts['failed']} executed witness replays failed")
    return errors, report


def recompute_wh_part3(rows_payload, summary_payload):
    """Recompute the corrected (Wh) part-3 headlines from corrected rows.

    Independent of the publication summarizer; operates on the physical-Wh
    exports only (results/source/decisive_rows_wh.json vs
    decisive_summary_wh.json).
    """
    errors = []
    part3 = rows_payload.get("part3", [])
    summary = (summary_payload or {}).get("part3", {})

    def stat(values):
        return {"median": median(values), "max": max(values), "n": len(values)} if values else None

    gaps = [r["gap_first_wh"] for r in part3 if r.get("gap_first_wh") is not None]
    gaps2 = [r["gap_second_wh"] for r in part3 if r.get("gap_second_wh") is not None]
    coverage = [c for r in part3 for c in r.get("coverage", [])]
    misses = [r for r in part3 for c in r.get("coverage", [])
              if c["menu_sites"] < c["exact_sites"]]
    refreshed_misses = [r for r in misses if r.get("menu") == "refreshed"]
    expected = {
        "gap_first_wh": stat(gaps),
        "gap_second_wh": stat(gaps2),
        "coverage_cells": len(coverage),
        "menu_below_exact_cells": len(misses),
    }
    for key, value in expected.items():
        if summary.get(key) != value:
            errors.append(f"part3 {key}: summary {summary.get(key)} != recomputed {value}")
    counts = {"first_positive": sum(1 for g in gaps if g > 0),
              "first_zero": sum(1 for g in gaps if g == 0)}
    report = dict(expected) | {"counts": counts,
                               "miss_groups": sorted({f"{r['origin']}|{r['phase']}|{r['menu']}"
                                                      for r in misses}),
                               "refreshed_misses": len(refreshed_misses)}
    return errors, report
