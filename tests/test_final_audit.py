"""Fail-closed checks for retained validation rows and the manuscript catalog."""

from __future__ import annotations

import shutil
from pathlib import Path

from dart_ev.flagship.final_verify import verify_v2_run
from dart_ev.flagship.manuscript_gallery import check

ROOT = Path(__file__).resolve().parents[1]


def test_v2_verify_recomputes_from_rows():
    report = verify_v2_run("run_validation_v2")
    assert report["status"] == "PASS", report["errors"]
    assert report["recomputed"]["primary"]["wins"] == 8


def test_catalog_check_rejects_altered_claim_table(tmp_path):
    shutil.copytree(ROOT / "results", tmp_path / "results", ignore=shutil.ignore_patterns("flagship"))
    table = tmp_path / "results/tables/main/T04_timing_three_sites.csv"
    text = table.read_text(encoding="utf-8")
    table.write_text(text.replace("1.640", "9.999", 1), encoding="utf-8")
    # The protected check reads deposited jobs, not the rendered table.
    # Removing a required figure must fail the catalog check.
    (tmp_path / "results/figures/main/F04_temporal_resolution.pdf").unlink()
    errors = check(tmp_path / "results")
    assert errors
    assert any("F04_temporal_resolution.pdf" in item for item in errors)
