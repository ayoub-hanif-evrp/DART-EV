"""Release-integrity tests (review step 3): canonical bytes, manifest
verification, manifest-builder rejection, fresh-process product checks,
Wh part-3 recomputation, rerun-order preservation and portable peak RSS.
"""

import importlib.util
import json
from pathlib import Path

import pytest

from dart_ev.release_integrity import (
    MANIFEST_NAME, canonical_bytes, check_fresh_product, digest, file_entry,
    files_equal, recompute_wh_part3, unexpected_files, verify_manifest)

ROOT = Path(__file__).resolve().parents[1]


def _load_builder():
    spec = importlib.util.spec_from_file_location(
        "build_release_manifest", ROOT / "scripts/build_release_manifest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_canonical_bytes_normalize_text_only():
    assert canonical_bytes("a.json", b'{"x": 1}\r\n{"y": 2}\r\n') == b'{"x": 1}\n{"y": 2}\n'
    assert canonical_bytes("a.md", b"one\rtwo\n") == b"one\ntwo\n"
    raw = bytes(range(256))  # binary payload incl. CR LF pairs stays raw
    assert canonical_bytes("a.png", raw) == raw
    assert canonical_bytes("a.pdf", raw) == raw


def test_digest_platform_independent_for_text(tmp_path):
    crlf = tmp_path / "crlf.json"
    lf = tmp_path / "lf.json"
    crlf.write_bytes(b'{"a": 1}\r\n{"b": 2}\r\n')
    lf.write_bytes(b'{"a": 1}\n{"b": 2}\n')
    assert digest("x.json", crlf.read_bytes()) == digest("x.json", lf.read_bytes())
    assert file_entry(tmp_path, "crlf.json")["sha256"] == file_entry(tmp_path, "lf.json")["sha256"]
    assert files_equal(crlf, lf)
    lf.write_bytes(b'{"a": 9}\n')
    assert not files_equal(crlf, lf)


def test_verify_manifest_detects_tamper_missing_and_self_hash(tmp_path):
    (tmp_path / "results/source").mkdir(parents=True)
    name = "results/source/a.json"
    (tmp_path / name).write_bytes(b'{"a": 1}\n')
    manifest = {"files": {name: file_entry(tmp_path, name)}}
    assert verify_manifest(tmp_path, manifest) == []
    (tmp_path / name).write_bytes(b'{"a": 2}\n')
    assert any("checksum mismatch" in e for e in verify_manifest(tmp_path, manifest))
    (tmp_path / name).unlink()
    assert any("missing" in e for e in verify_manifest(tmp_path, manifest))
    selfish = {"files": {MANIFEST_NAME: {"bytes": 0, "sha256": "x"}}}
    assert any("itself" in e for e in verify_manifest(tmp_path, selfish))


def test_builder_rejects_missing_unexpected_and_self_hash(tmp_path):
    builder = _load_builder()
    source = tmp_path / "results/source"
    source.mkdir(parents=True)
    (source / "a.json").write_bytes(b"{}\n")
    assert set(builder.build_entries(tmp_path, ["results/source/a.json"])) == \
        {"results/source/a.json"}
    with pytest.raises(ValueError, match="missing"):
        builder.build_entries(tmp_path, ["results/source/gone.json"])
    (source / "stray.json").write_bytes(b"{}\n")
    with pytest.raises(ValueError, match="not covered"):
        builder.build_entries(tmp_path, ["results/source/a.json"])
    with pytest.raises(ValueError, match="itself"):
        builder.build_entries(tmp_path, [MANIFEST_NAME])
    assert unexpected_files(tmp_path, ["results/source/a.json"]) == ["results/source/stray.json"]


def _fresh_payload():
    workers, rows = [], []
    for seq in range(2):
        for rep in range(2):
            workers.append({"sequence": seq, "repeat": rep, "method": "m",
                            "peak_rss_mib": 10.0, "worker_wall_ms": 1.0, "python": "3.12"})
            rows.append({"sequence": seq, "repeat": rep, "phase": "p", "method": "m",
                         "witness_replay_ok": True if (seq + rep) % 2 else None,
                         "rows_signature": {"thresholds": "t", "witnesses": "w"}})
    return {"workers": workers, "rows": rows}


def test_fresh_product_counts_nulls_separately():
    errors, report = check_fresh_product(_fresh_payload(), sequences=2, repeats=2,
                                          expected_methods=1)
    assert errors == []
    assert report["witness_replays"] == {"executed_ok": 2, "failed": 0, "not_applicable": 2}
    assert report["signature_mismatch_cells"] == 0


def test_fresh_product_rejects_duplicates_gaps_and_failures():
    payload = _fresh_payload()
    payload["workers"].append(dict(payload["workers"][0]))
    errors, _ = check_fresh_product(payload, sequences=2, repeats=2, expected_methods=1)
    assert any("duplicate" in e for e in errors)
    payload = _fresh_payload()
    payload["workers"].pop()
    errors, _ = check_fresh_product(payload, sequences=2, repeats=2, expected_methods=1)
    assert any("incomplete" in e for e in errors)
    payload = _fresh_payload()
    payload["rows"][0]["witness_replay_ok"] = False
    errors, report = check_fresh_product(payload, sequences=2, repeats=2, expected_methods=1)
    assert report["witness_replays"]["failed"] == 1 and errors


def _part3_rows():
    return {"part3": [
        {"origin": "o1", "phase": "restriction", "menu": "static", "gap_first_wh": 4.0,
         "gap_second_wh": None,
         "coverage": [{"battery_wh": 1608, "exact_sites": 2, "menu_sites": 1}]},
        {"origin": "o1", "phase": "restriction", "menu": "refreshed", "gap_first_wh": 0.0,
         "gap_second_wh": 45.6,
         "coverage": [{"battery_wh": 1608, "exact_sites": 2, "menu_sites": 2}]},
    ]}


def test_recompute_wh_part3_and_tamper_rejection():
    summary = {"part3": {"gap_first_wh": {"median": 2.0, "max": 4.0, "n": 2},
                         "gap_second_wh": {"median": 45.6, "max": 45.6, "n": 1},
                         "coverage_cells": 2, "menu_below_exact_cells": 1}}
    errors, report = recompute_wh_part3(_part3_rows(), summary)
    assert errors == []
    assert report["counts"] == {"first_positive": 1, "first_zero": 1}
    assert report["miss_groups"] == ["o1|restriction|static"]
    assert report["refreshed_misses"] == 0
    summary["part3"]["gap_first_wh"]["median"] = 46.0  # factor-of-ten style tamper
    errors, _ = recompute_wh_part3(_part3_rows(), summary)
    assert errors


def test_decisive_summary_write_preserves_fresh_block(tmp_path, monkeypatch):
    from dart_ev.realism import decisive
    target = tmp_path / "decisive_summary.json"
    target.write_bytes(json.dumps(
        {"part1": {}, "part1_fresh_process": {"workers": 120}}).encode("utf-8"))
    monkeypatch.setattr(decisive, "SUMMARY_PATH", target)
    decisive._write_summary({"part1": {"rerun": True}})
    written = json.loads(target.read_text(encoding="utf-8"))
    assert written["part1"] == {"rerun": True}
    assert written["part1_fresh_process"] == {"workers": 120}


def test_peak_rss_portable_and_positive():
    from dart_ev.realism.decisive_fresh import _peak_rss_mib
    value = _peak_rss_mib()
    assert isinstance(value, float) and value > 0


def test_checkpoint_resume_requires_sealed_identity(tmp_path):
    from dart_ev.realism.decisive_fresh import _checkpoint_valid, _protocol_sha256
    path = tmp_path / "s0_r0_m.json"
    path.write_bytes(json.dumps({"sequence": 0, "repeat": 0, "method": "m",
                                 "protocol_sha256": "sealed"}).encode("utf-8"))
    assert _checkpoint_valid(path, 0, 0, "m", "sealed")
    assert not _checkpoint_valid(path, 0, 0, "m", "other-protocol")
    assert not _checkpoint_valid(path, 1, 0, "m", "sealed")
    path.write_bytes(b"not json")
    assert not _checkpoint_valid(path, 0, 0, "m", "sealed")
    assert len(_protocol_sha256()) == 64
