"""Rebuild results/verification/release_manifest.json deposit checksums.

Preserves the deposited file set, refreshes canonical sha256/bytes for
every entry, and adds the decisive-panel deposit files.  Hashing is over
canonical bytes (see dart_ev.release_integrity): UTF-8 text normalized to
LF, binary payloads raw, so the manifest equals committed blob hashes on
every platform.  The builder fails on missing expected files, on
deposited-category files it does not cover, and never hashes the manifest
itself.  Run after any publication build that changes deposited artifacts;
scripts/verify_final_release.py then reconciles manuscript values against
the refreshed inventory.
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dart_ev.release_integrity import (  # noqa: E402
    MANIFEST_NAME, POLICY, file_entry, unexpected_files)

MANIFEST = ROOT / MANIFEST_NAME
EXTRA = [
    "configs/decisive_manifest.json",
    "configs/decisive_amendment_01.json",
    "results/source/comparator_verification.json",
    "results/source/decisive_extensions.json",
    "results/source/decisive_fresh_rows.json",
    "results/source/decisive_menu3.json",
    "results/source/decisive_rows.json",
    "results/source/decisive_summary.json",
    "results/source/decisive_rows_wh.json",
    "results/source/decisive_summary_wh.json",
    "results/source/decisive_extensions_wh.json",
    "results/source/decisive_menu3_wh.json",
    "results/source/menu_diagnostic_wh.json",
    "results/source/decisive_fresh_rows_wh.json",
    "results/verification/unit_correction.json",
    "results/verification/correctness_receipt.json",
    "results/verification/menu_repricing.json",
    "results/verification/benchmark_smoke.json",
    "results/verification/fair_campaign_receipt.json",
    "results/verification/fair_campaign_timing_amendment.json",
    "results/source/fair_campaign/rows.json",
    "results/source/fair_campaign/summary.json",
    "results/source/fair_campaign/scientific_conclusion.md",
    "results/verification/package2_campaign_receipt.json",
    "results/source/package2_campaign/rows.json",
    "results/source/package2_campaign/summary.json",
    "results/source/package2_campaign/scientific_conclusion.md",
    "results/source/package2_campaign/planned_jobs.json",
    "configs/package2_corrected_campaign.yaml",
    "configs/package2_corrected_campaign.lock.json",
    "results/verification/package3_physical_receipt.json",
    "configs/release_active_amendment_01.json",
    "results/source/package3_physical/preflight.json",
    "results/source/package3_physical/forecasts.json",
    "results/source/package3_physical/outcomes.json",
    "results/source/package3_physical/cases.json",
    "results/source/package3_physical/summary.json",
    "results/source/package3_physical/ablations.json",
    "results/source/package3_physical/raw_readback.json",
    "results/source/package3_physical/traces.json.gz",
    "results/source/package3_physical/scientific_conclusion.md",
    "results/source/package3_physical/diagnosis_step8_rank2.md",
    "configs/physical_validation_package3.yaml",
    "configs/physical_validation_package3.lock.json",
    "results/verification/step8_physical_receipt.json",
    "results/verification/replication_bundle.json",
    "results/verification/archives.json",
    "results/source/validated_claims.json",
    "FINAL_REPORT.md",
    "results/source/step8_physical/preflight.json",
    "results/source/step8_physical/forecasts.json",
    "results/source/step8_physical/outcomes.json",
    "results/source/step8_physical/cases.json",
    "results/source/step8_physical/summary.json",
    "results/source/step8_physical/ablations.json",
    "results/source/step8_physical/raw_readback.json",
    "results/source/step8_physical/traces.json.gz",
    "results/source/step8_physical/scientific_conclusion.md",
    "configs/physical_validation_step8.yaml",
    "configs/physical_validation_step8.lock.json",
    "configs/review_benchmark_protocol.yaml",
    "configs/review_benchmark.lock.json",
    "configs/menu_protocol.yaml",
    "results/source/menu_diagnostic.json",
    "results/source/prior/study_area_map.json",
    "results/source/prior/osm_coastline_casablanca.json",
    "results/figures/main/F01_study_area.png",
    "results/figures/main/F02_charging_accessibility.png",
    "results/figures/main/F03_compression.png",
    "results/figures/main/F04_computational_performance.png",
    "results/figures/main/F05_feasibility_validation.png",
    "results/tables/main/T01_compression.md",
    "results/tables/main/T02_repeated_revision_performance.md",
    "results/tables/main/T03_short_workload_comparison.md",
    "results/tables/main/T04_physical_validation.md",
    "results/tables/supplementary/ST01_charging_thresholds.md",
    "results/tables/supplementary/ST02_discretization_and_resource_caps.md",
    "results/tables/supplementary/ST03_validation_details.md",
]
# Deliberately removed deposits (archived: docs/cleanup_receipt.md).
RETIRED = {
    "results/source/prior/study_map_lonlat.json",
    "results/figures/main/F01_method.png",
    "results/figures/main/F02_study_area.png",
    "results/figures/main/F04_repeated_revisions.png",
    "results/figures/main/F05_short_lifecycle.png",
    "results/figures/main/F06_physical_validation.png",
    "results/figures/supplementary/S01_discretization.png",
    "results/figures/supplementary/S02_charging_access.png",
    "results/figures/supplementary/S03_validation_diagnostics.png",
    "results/tables/main/T01_study_and_exactness.md",
    "results/tables/main/T02_compression.md",
    "results/tables/main/T03_computational_performance.md",
    "results/tables/main/T04_prediction_and_feasibility.md",
    "results/tables/supplementary/ST01_validation_details.md",
    "results/tables/supplementary/ST02_discretization_and_ablation.md",
    "results/tables/supplementary/ST03_benchmark_details.md",
}


def build_entries(root, covered):
    """Canonical manifest entries, raising on missing or uncovered files."""
    if MANIFEST_NAME in covered:
        raise ValueError("manifest must not hash itself")
    missing = sorted(name for name in covered if not (root / name).is_file())
    if missing:
        raise ValueError(f"expected deposited files missing: {missing}")
    uncovered = unexpected_files(root, covered)
    if uncovered:
        raise ValueError(
            "deposited-category files not covered by the manifest "
            f"(add deliberately to EXTRA): {uncovered}")
    return {name: file_entry(root, name) for name in sorted(covered)}


def main():
    previous = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    covered = sorted((set(previous) | set(EXTRA)) - RETIRED)
    refreshed = build_entries(ROOT, covered)
    payload = {"policy": POLICY, "count": len(refreshed), "files": refreshed}
    MANIFEST.write_bytes(
        (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8"))
    print(f"release manifest refreshed: {len(refreshed)} files (canonical bytes)")


if __name__ == "__main__":
    main()
