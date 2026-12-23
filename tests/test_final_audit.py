"""Fail-closed final-audit verification and public CLI tamper checks."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from dart_ev.flagship.final_verify import verify_study, verify_v2_run

ROOT = Path(__file__).resolve().parents[1]


def test_v2_verify_recomputes_from_rows():
    report = verify_v2_run("run_validation_v2")
    assert report["status"] == "PASS", report["errors"]
    assert report["recomputed"]["primary"]["wins"] == 8


def _cli(args, cwd=None):
    env = dict(**{k: v for k, v in __import__("os").environ.items()})
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "dart_ev.flagship.journal", *args],
        cwd=str(cwd or ROOT),
        env=env,
        capture_output=True,
        text=True,
    )


def _copy_v2(tmp: Path):
    shutil.copytree(ROOT / "configs/flagship/validation_v2", tmp / "configs/flagship/validation_v2")
    shutil.copytree(ROOT / "results/flagship/validation_v2/run_validation_v2", tmp / "results/flagship/validation_v2/run_validation_v2")
    shutil.copytree(ROOT / "paper/flagship/journal_assets_v2", tmp / "paper/flagship/journal_assets_v2")
    # Historical audits read several deposited files. Link the rest of the tree.
    for rel in (
        "results/flagship/validation_v1",
        "results/flagship/application",
        "results/v2/baseline_corrected",
        "configs/flagship/validation_v1",
        "results/flagship/confirmatory",
        "results/flagship/evidence_closure",
    ):
        src = ROOT / rel
        dst = tmp / rel
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst)
    return tmp


def test_cli_rejects_missing_row(tmp_path):
    root = _copy_v2(tmp_path)
    rows = root / "results/flagship/validation_v2/run_validation_v2/rows.jsonl"
    lines = rows.read_text(encoding="utf-8").splitlines()
    rows.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    proc = _cli(["verify", "--offline", "--study", "validation_v2", "--run-id", "run_validation_v2", "--root", str(root)])
    assert proc.returncode != 0


def test_cli_rejects_duplicate_row(tmp_path):
    root = _copy_v2(tmp_path)
    rows = root / "results/flagship/validation_v2/run_validation_v2/rows.jsonl"
    lines = rows.read_text(encoding="utf-8").splitlines()
    rows.write_text("\n".join(lines + [lines[0]]) + "\n", encoding="utf-8")
    proc = _cli(["verify", "--offline", "--study", "validation_v2", "--run-id", "run_validation_v2", "--root", str(root)])
    assert proc.returncode != 0


def test_cli_rejects_wrong_run(tmp_path):
    root = _copy_v2(tmp_path)
    proc = _cli(["verify", "--offline", "--study", "validation_v2", "--run-id", "run_does_not_exist", "--root", str(root)])
    assert proc.returncode != 0


def test_cli_rejects_stale_summary(tmp_path):
    root = _copy_v2(tmp_path)
    summary_path = root / "results/flagship/validation_v2/run_validation_v2/summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["primary_mixed_cached_demand_over_cached_topk"]["median"] = 999.999
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    proc = _cli(["verify", "--offline", "--study", "validation_v2", "--run-id", "run_validation_v2", "--root", str(root)])
    assert proc.returncode != 0


def test_cli_rejects_corrupted_phase_digest(tmp_path):
    root = _copy_v2(tmp_path)
    rows = root / "results/flagship/validation_v2/run_validation_v2/rows.jsonl"
    parsed = [json.loads(line) for line in rows.read_text(encoding="utf-8").splitlines() if line.strip()]
    parsed[0]["phase_digests"][3] = "0" * 64
    rows.write_text("\n".join(json.dumps(r) for r in parsed) + "\n", encoding="utf-8")
    proc = _cli(["verify", "--offline", "--study", "validation_v2", "--run-id", "run_validation_v2", "--root", str(root)])
    assert proc.returncode != 0


def _copy_final(tmp: Path):
    shutil.copytree(ROOT / "configs/flagship/validation_v2", tmp / "configs/flagship/validation_v2")
    shutil.copytree(ROOT / "configs/flagship/final_audit", tmp / "configs/flagship/final_audit")
    shutil.copytree(ROOT / "results/flagship/final_audit/run_corrected_timing", tmp / "results/flagship/final_audit/run_corrected_timing")
    for name in ("v2_service_audit.json", "ten_site_sensitivity.json", "collection_checksums.json"):
        src = ROOT / "results/flagship/final_audit" / name
        dst = tmp / "results/flagship/final_audit" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    shutil.copytree(ROOT / "paper/flagship/figure_collection", tmp / "paper/flagship/figure_collection")
    return tmp


def test_cli_rejects_altered_table_cell(tmp_path):
    root = _copy_final(tmp_path)
    table = root / "paper/flagship/figure_collection/tables/T03_ratios_and_blocks.md"
    text = table.read_text(encoding="utf-8")
    table.write_text(text.replace("2.0363", "999.999", 1), encoding="utf-8")
    proc = _cli(["verify", "--offline", "--study", "final_audit", "--run-id", "run_corrected_timing", "--root", str(root)])
    assert proc.returncode != 0


def test_cli_rejects_altered_png(tmp_path):
    root = _copy_final(tmp_path)
    png = root / "paper/flagship/figure_collection/figures/F01_mixed_primary.png"
    data = bytearray(png.read_bytes())
    data[-8] ^= 0xFF
    png.write_bytes(data)
    proc = _cli(["verify", "--offline", "--study", "final_audit", "--run-id", "run_corrected_timing", "--root", str(root)])
    assert proc.returncode != 0


def test_cli_rejects_missing_certificate_case(tmp_path):
    root = _copy_final(tmp_path)
    audit_path = root / "results/flagship/final_audit/v2_service_audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    drop = audit["records"][0]["case_id"]
    audit["records"] = [r for r in audit["records"] if r["case_id"] != drop]
    audit_path.write_text(json.dumps(audit) + "\n", encoding="utf-8")
    proc = _cli(["verify", "--offline", "--study", "final_audit", "--run-id", "run_corrected_timing", "--root", str(root)])
    assert proc.returncode != 0
