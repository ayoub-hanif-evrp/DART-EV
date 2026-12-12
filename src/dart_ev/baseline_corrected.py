"""STEP 01 corrected reporting: recompute from deposited package2 records.

Writes only under ``results/v2/baseline_corrected/``. Never mutates sealed
``results/source/**`` deposits or ``archive/``.
"""

from __future__ import annotations

import hashlib
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from dart_ev.release_figures import compression_stats, compression_stats_legacy_mixed, package2_rows

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/v2/baseline_corrected"
ROWS_PATH = ROOT / "results/source/package2_campaign/rows.json"
SUMMARY_PATH = ROOT / "results/source/package2_campaign/summary.json"
MANUSCRIPT = ROOT / "paper/MANUSCRIPT.tex"


def _median(values):
    return None if not values else statistics.median(values)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compression_panel(rows=None, *, budget_s=300, k="2"):
    """Single-horizon compression panel with placement vs repeat structure."""
    rows = package2_rows() if rows is None else rows
    key = str(k)
    profiles = [r for r in rows
                if r.get("kind_name") == "compression_profile" and r.get("budget_s") == budget_s]
    out = {"budget_s": budget_s, "k": int(k), "by_S": {}, "row_count": len(profiles)}
    for S in sorted({r["S"] for r in profiles}):
        subset = [r for r in profiles if r["S"] == S and key in r.get("by_k", {})]
        by_placement = defaultdict(list)
        for r in subset:
            by_placement[r["placement"]["placement_seed"]].append(r)
        placement_medians = []
        for seed, group in sorted(by_placement.items()):
            reds = [g["by_k"][key]["label_reduction_1_minus_Lk_over_La"] for g in group]
            placement_medians.append({
                "placement_seed": seed,
                "n_repeats": len(group),
                "reduction_median_over_repeats": _median(reds),
                "Lk_median": _median([g["by_k"][key]["labels"]["index-topk"]["total_labels"] for g in group]),
                "La_median": _median([g["by_k"][key]["labels"]["index-allsite"]["total_labels"] for g in group]),
            })
        blocks = [r["by_k"][key] for r in subset]
        # Identity check available from deposited totals only: reduction == 1 - Lk/La.
        identity_ok = []
        for r in subset:
            b = r["by_k"][key]
            lk = b["labels"]["index-topk"]["total_labels"]
            la = b["labels"]["index-allsite"]["total_labels"]
            reported = b["label_reduction_1_minus_Lk_over_La"]
            expected = None if la == 0 else round(1.0 - lk / la, 6)
            identity_ok.append(reported == expected)
        out["by_S"][str(S)] = {
            "n_rows": len(subset),
            "n_placements": len(by_placement),
            "repeats": sorted({r.get("repeat") for r in subset}),
            "hypothetical_sites": sum(
                not site.startswith("curated/") for site in subset[0]["placement"]["site_ids"]),
            "label_reduction_median_over_rows": _median(
                b["label_reduction_1_minus_Lk_over_La"] for b in blocks),
            "label_reduction_median_of_placement_medians": _median(
                p["reduction_median_over_repeats"] for p in placement_medians),
            "Lk_median": _median(b["labels"]["index-topk"]["total_labels"] for b in blocks),
            "La_median": _median(b["labels"]["index-allsite"]["total_labels"] for b in blocks),
            "S_x_median_of_medians": _median(b["labels"]["index-allsite"]["S_x"]["median"] for b in blocks),
            "cold_topk_ms_median": _median(b["cold_label_ms"]["index-topk"] for b in blocks),
            "cold_allsite_ms_median": _median(b["cold_label_ms"]["index-allsite"] for b in blocks),
            "local_repair_ms_median": _median(
                r["edits"]["index-topk"]["local_repair_ms"] for r in subset if "edits" in r),
            "broad_repair_ms_median": _median(
                r["edits"]["index-topk"]["broad_repair_ms"] for r in subset if "edits" in r),
            "reduction_equals_1_minus_Lk_over_La_all_rows": all(identity_ok),
            "per_state_Lk_identity_verifiable_from_deposit": False,
            "per_state_Lk_identity_note": (
                "Compact deposits store S_x summary stats only, not per-state histograms; "
                "L_k = sum_x min(k, S_x) cannot be recomputed from the deposit."
            ),
            "placements": placement_medians,
        }
    return out


def multi_k_analysis(rows=None):
    """Extract available k in {1,2,3,5,10,25} by horizon and S from deposits."""
    rows = package2_rows() if rows is None else rows
    profiles = [r for r in rows if r.get("kind_name") == "compression_profile"]
    out = {"by_budget_s": {}, "available_k": sorted({int(k) for r in profiles for k in r.get("by_k", {})})}
    for budget in sorted({r["budget_s"] for r in profiles}):
        block = {}
        for S in sorted({r["S"] for r in profiles if r["budget_s"] == budget}):
            subset = [r for r in profiles if r["budget_s"] == budget and r["S"] == S]
            k_block = {}
            for k in sorted({int(k) for r in subset for k in r.get("by_k", {})}):
                key = str(k)
                present = [r for r in subset if key in r["by_k"]]
                if not present:
                    continue
                blocks = [r["by_k"][key] for r in present]
                reds = [b["label_reduction_1_minus_Lk_over_La"] for b in blocks
                        if b["label_reduction_1_minus_Lk_over_La"] is not None]
                k_block[key] = {
                    "n_rows": len(present),
                    "n_placements": len({r["placement"]["placement_seed"] for r in present}),
                    "label_reduction_median": _median(reds),
                    "Lk_median": _median(b["labels"]["index-topk"]["total_labels"] for b in blocks),
                    "La_median": _median(b["labels"]["index-allsite"]["total_labels"] for b in blocks),
                    "S_x_median_of_medians": _median(
                        b["labels"]["index-allsite"]["S_x"]["median"] for b in blocks),
                    "cold_topk_ms_median": _median(b["cold_label_ms"]["index-topk"] for b in blocks),
                    "cold_allsite_ms_median": _median(b["cold_label_ms"]["index-allsite"] for b in blocks),
                }
            block[str(S)] = {"n_rows": len(subset), "by_k": k_block}
        out["by_budget_s"][str(budget)] = block
    return out


def origin_scaling_audit(rows=None):
    """Audit deposited origin-scaling rows; timings marked REQUIRES_RERUN."""
    rows = package2_rows() if rows is None else rows
    scale = [r for r in rows if (r.get("kind_name") or r.get("job")) == "origin_scaling"]
    ok = [r for r in scale if r.get("status") == "ok"]
    return {
        "jobs_total": len(scale),
        "jobs_ok": len(ok),
        "jobs_resource_limit": sum(r.get("status") == "resource_limit" for r in scale),
        "threshold_comparisons_executed_in_deposit": 0,
        "threshold_comparisons_note": (
            "Historical origin_scaling rows contain no threshold_comparisons_executed field. "
            "Jobs completed, but equality comparisons were not recorded. Future runs after the "
            "STEP 01 harness fix record comparisons and mismatches."
        ),
        "demand_timing_status": "REQUIRES_RERUN",
        "demand_timing_defect": (
            "origin_scaling_job previously set demand_prep_query_ms = wall(prep+query) + _prep_ms, "
            "double-counting ExactAdapter preparation. Deposited demand_prep_query_ms / "
            "demand_standalone_ms cannot be corrected from compact records (no separate prep/query "
            "components were stored)."
        ),
        "index_topk_timings_status": "USABLE",
        "index_topk_note": (
            "index_topk_cold_ms / query / lifecycle do not use the demand prep double-count path."
        ),
        "rerun_protocol": {
            "command": "python -m dart_ev.realism.package2_campaign run  # origin_scaling jobs only if subset tooling added",
            "authorization_required": True,
            "scope": "origin_scaling panel cells only; do not relaunch full 114-job campaign without approval",
            "expected_new_fields": [
                "demand_prep_ms", "demand_query_ms", "threshold_comparisons_executed",
                "threshold_mismatch_spots", "mismatches",
            ],
        },
        "cells": [
            {
                "origins": r["origins"], "budget_s": r["budget_s"], "step_s": r["step_s"],
                "repeat": r.get("repeat"),
                "index_topk_lifecycle_ms": r.get("index_topk_lifecycle_ms"),
                "demand_prep_query_ms_deposited": r.get("demand_prep_query_ms"),
                "demand_standalone_ms_deposited": r.get("demand_standalone_ms"),
                "demand_timing_status": "REQUIRES_RERUN",
            }
            for r in ok
        ],
    }


def old_versus_corrected(rows=None):
    rows = package2_rows() if rows is None else rows
    legacy = compression_stats_legacy_mixed(rows)
    principal = compression_stats(rows, budget_s=300)
    sensitivity = compression_stats(rows, budget_s=600)
    sealed = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))["compression"]["by_S_k2"]
    comparison = {}
    for S in sorted(set(legacy) | set(principal) | set(sensitivity)):
        comparison[str(S)] = {
            "sealed_summary": sealed.get(str(S)),
            "legacy_mixed_recomputed": None if S not in legacy else {
                "n": legacy[S]["n"], "reduction": legacy[S]["reduction"]},
            "corrected_300s": None if S not in principal else {
                "n": principal[S]["n"], "reduction": principal[S]["reduction"],
                "placements": principal[S]["placements"]},
            "corrected_600s": None if S not in sensitivity else {
                "n": sensitivity[S]["n"], "reduction": sensitivity[S]["reduction"],
                "placements": sensitivity[S]["placements"]},
        }
    return comparison


def manuscript_quarantine():
    text = MANUSCRIPT.read_text(encoding="utf-8") if MANUSCRIPT.is_file() else ""
    issues = []
    checks = [
        ("F01_method.png", "Obsolete method figure path; file removed from results/figures/main/"),
        ("F02_study_area.png", "Obsolete study-area filename; current map is F01_study_area.png"),
        ("F03_prediction_accuracy.png", "Obsolete figure name relative to results-final-v1 package"),
        ("F04_charging_access.png", "Obsolete figure name; current is F02_charging_accessibility.png"),
        ("F05_update_performance.png", "Obsolete figure name; superseded by F04_computational_performance.png"),
        ("F06_scalability.png", "Obsolete figure; not in results-final-v1 five-figure package"),
        ("LocalRatio", "Macro-bound timing claims from earlier decisive/release panels; verify before reuse"),
        ("OldPipelineRatio", "Historical unequal-service / old pipeline ratio macro; invalidated lineage"),
        ("GateResult", "Historical gate wording tied to older timing contract"),
    ]
    for needle, note in checks:
        if needle in text:
            issues.append({"match": needle, "status": "STALE_OR_OBSOLETE", "note": note})
    issues.append({
        "match": "mixed-horizon compression in RESULTS/T01/F03",
        "status": "CORRECTED_IN_V2",
        "note": (
            "Historical RESULTS/T01/F03 used sealed mixed-horizon aggregation. "
            "Corrected 300 s / 600 s panels are under results/v2/baseline_corrected/."
        ),
    })
    issues.append({
        "match": "short-panel 1.239× / 2.119× unequal-service speedups",
        "status": "INVALIDATED_HISTORICAL_ONLY",
        "note": "Preserved as historical invalidations; must not be carried into v2 claims.",
    })
    return {
        "manuscript_path": "paper/MANUSCRIPT.tex",
        "manuscript_sha256": _sha256(MANUSCRIPT) if MANUSCRIPT.is_file() else None,
        "action": "quarantine_only_no_rewrite",
        "issues": issues,
    }


def job_completion_vs_comparisons():
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    rows = json.loads(ROWS_PATH.read_text(encoding="utf-8"))["records"]
    with_mismatch_field = [r for r in rows if "mismatches" in r]
    comparisons_jobs = [
        r for r in rows
        if r.get("status") == "ok" and r.get("kind_name") in {
            "compression_profile", "lifecycle_design", "long_revision"}
    ]
    return {
        "jobs_total": summary["jobs_total"],
        "jobs_ok": summary["jobs_ok"],
        "jobs_resource_limit": summary["jobs_resource_limit"],
        "mismatch_total_reported": summary["mismatch_total"],
        "wording": (
            "All 114 jobs completed, with zero mismatches in the executed comparisons "
            "recorded on compression, lifecycle and long-revision jobs. Origin-scaling "
            "jobs completed but historically did not record threshold equality comparisons."
        ),
        "jobs_with_mismatch_field": len(with_mismatch_field),
        "ok_jobs_in_comparison_kinds": len(comparisons_jobs),
        "origin_scaling_ok": sum(
            1 for r in rows
            if (r.get("kind_name") or r.get("job")) == "origin_scaling" and r.get("status") == "ok"),
    }


def _md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines)


def render_markdown(payload):
    principal = payload["compression_300s"]
    sensitivity = payload["compression_600s"]
    legacy = payload["old_versus_corrected"]
    lines = [
        "# Baseline-corrected reporting (STEP 01)",
        "",
        f"Generated UTC: `{payload['sealed_utc']}`",
        f"Source rows SHA-256: `{payload['source_rows_sha256']}`",
        f"Source summary SHA-256: `{payload['source_summary_sha256']}`",
        "",
        "## 01A — Compression by horizon (k = 2)",
        "",
        "### Principal panel (300 s, 5 s step)",
        "",
        _md_table(
            ["S", "Rows", "Placements", "Median reduction", "Lk median", "La median", "Hypothetical added"],
            [
                [
                    S,
                    block["n_rows"],
                    block["n_placements"],
                    f"{100 * block['label_reduction_median_over_rows']:.2f}%",
                    block["Lk_median"],
                    block["La_median"],
                    block["hypothetical_sites"],
                ]
                for S, block in principal["by_S"].items()
            ],
        ),
        "",
        "### Sensitivity panel (600 s)",
        "",
        _md_table(
            ["S", "Rows", "Placements", "Median reduction", "Lk median", "La median"],
            [
                [
                    S,
                    block["n_rows"],
                    block["n_placements"],
                    f"{100 * block['label_reduction_median_over_rows']:.4f}%",
                    block["Lk_median"],
                    block["La_median"],
                ]
                for S, block in sensitivity["by_S"].items()
            ],
        ),
        "",
        "### Old (mixed) vs corrected",
        "",
        _md_table(
            ["S", "Sealed n", "Sealed reduction", "Corrected 300s n", "Corrected 300s reduction",
             "Corrected 600s n", "Corrected 600s reduction"],
            [
                [
                    S,
                    (v["sealed_summary"] or {}).get("n"),
                    (v["sealed_summary"] or {}).get("label_reduction_median"),
                    (v["corrected_300s"] or {}).get("n"),
                    (v["corrected_300s"] or {}).get("reduction"),
                    (v["corrected_600s"] or {}).get("n"),
                    (v["corrected_600s"] or {}).get("reduction"),
                ]
                for S, v in legacy.items()
            ],
        ),
        "",
        "## 01B — Origin-scaling audit",
        "",
        f"- Demand timings: **{payload['origin_scaling']['demand_timing_status']}**",
        f"- Index timings: **{payload['origin_scaling']['index_topk_timings_status']}**",
        f"- Historical threshold comparisons executed in deposit: "
        f"**{payload['origin_scaling']['threshold_comparisons_executed_in_deposit']}**",
        "",
        payload["origin_scaling"]["demand_timing_defect"],
        "",
        "## 01C — Multi-k evidence",
        "",
        f"Available k values in deposits: {payload['multi_k']['available_k']}",
        "",
        "See `multi_k_analysis.json` for per-horizon / per-S / per-k medians.",
        "Per-state identity `L_k = Σ min(k,S_x)` is **not** verifiable from compact deposits.",
        "",
        "## Manuscript quarantine",
        "",
        f"Issues flagged: {len(payload['manuscript_quarantine']['issues'])} "
        "(see `manuscript_correction_register.json`). Manuscript not rewritten.",
        "",
        "## Job completion wording",
        "",
        payload["job_completion_vs_comparisons"]["wording"],
        "",
    ]
    return "\n".join(lines) + "\n"


def build(out_dir: Path | None = None):
    out = Path(out_dir) if out_dir else OUT
    out.mkdir(parents=True, exist_ok=True)
    rows = package2_rows()
    all_rows = json.loads(ROWS_PATH.read_text(encoding="utf-8"))["records"]
    sealed_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "kind": "baseline_corrected_step01",
        "sealed_utc": sealed_utc,
        "source_rows_sha256": _sha256(ROWS_PATH),
        "source_summary_sha256": _sha256(SUMMARY_PATH),
        "compression_300s": compression_panel(rows, budget_s=300),
        "compression_600s": compression_panel(rows, budget_s=600),
        "compression_stats_helper_300s": {
            str(S): v for S, v in compression_stats(rows, budget_s=300).items()},
        "compression_stats_helper_600s": {
            str(S): v for S, v in compression_stats(rows, budget_s=600).items()},
        "old_versus_corrected": old_versus_corrected(rows),
        "multi_k": multi_k_analysis(rows),
        "origin_scaling": origin_scaling_audit(all_rows),
        "job_completion_vs_comparisons": job_completion_vs_comparisons(),
        "manuscript_quarantine": manuscript_quarantine(),
        "reference_checks": {
            "n_300_per_S": {str(S): compression_panel(rows, budget_s=300)["by_S"][str(S)]["n_rows"]
                            for S in (3, 10, 25, 50, 100)},
            "n_600_S3": compression_panel(rows, budget_s=600)["by_S"]["3"]["n_rows"],
            "n_600_S25": compression_panel(rows, budget_s=600)["by_S"]["25"]["n_rows"],
            "reduction_300_S25": compression_panel(rows, budget_s=300)["by_S"]["25"][
                "label_reduction_median_over_rows"],
            "reduction_600_S25": compression_panel(rows, budget_s=600)["by_S"]["25"][
                "label_reduction_median_over_rows"],
            "reduction_300_S100": compression_panel(rows, budget_s=300)["by_S"]["100"][
                "label_reduction_median_over_rows"],
            "reduction_600_S3": compression_panel(rows, budget_s=600)["by_S"]["3"][
                "label_reduction_median_over_rows"],
        },
    }
    (out / "summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "compression_300s.json").write_text(
        json.dumps(payload["compression_300s"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "compression_600s.json").write_text(
        json.dumps(payload["compression_600s"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "multi_k_analysis.json").write_text(
        json.dumps(payload["multi_k"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "origin_scaling_audit.json").write_text(
        json.dumps(payload["origin_scaling"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "old_versus_corrected.json").write_text(
        json.dumps(payload["old_versus_corrected"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "manuscript_correction_register.json").write_text(
        json.dumps(payload["manuscript_quarantine"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "REPORT.md").write_text(render_markdown(payload), encoding="utf-8")

    # Simple corrected table markdown (no figure binary regeneration required for gate).
    table_rows = []
    for S, block in payload["compression_300s"]["by_S"].items():
        table_rows.append(
            f"| {S} | {block['n_rows']} | {block['n_placements']} | "
            f"{100 * block['label_reduction_median_over_rows']:.2f}% | "
            f"{block['Lk_median']} | {block['La_median']} |"
        )
    (out / "T01_compression_300s.md").write_text(
        "\n".join([
            "# Table (v2). Label compression at k = 2, 300 s principal panel",
            "",
            "| S | Rows | Placements | Median labels removed | Lk median | La median |",
            "| --- | --- | --- | --- | --- | --- |",
            *table_rows,
            "",
            "Medians over deposited profile rows at budget_s = 300, step_s = 5. "
            "600 s sensitivity is separate (`compression_600s.json`). "
            "Label counts are not RAM.",
            "",
        ]),
        encoding="utf-8",
    )
    return payload


def main(argv=None):
    payload = build()
    print(json.dumps({
        "out": str(OUT),
        "reference_checks": payload["reference_checks"],
        "demand_timing_status": payload["origin_scaling"]["demand_timing_status"],
        "manuscript_issues": len(payload["manuscript_quarantine"]["issues"]),
    }, indent=2))


if __name__ == "__main__":
    main()
