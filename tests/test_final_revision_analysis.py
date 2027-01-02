"""Checks for the post-revision ranking, traffic and rounding analysis."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "results" / "flagship" / "final_revision" / "analysis"


def _csv(name):
    with (ANALYSIS / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_delta_identity_and_reversal_concentration():
    rows = _csv("reversal_diagnostics.csv")
    assert len(rows) == 430
    assert max(float(row["identity_abs_error_wh"]) for row in rows) == 0.0
    reversals = [row for row in rows if row["reversal"] == "True"]
    assert len(reversals) == 41
    assert all(row["condition"] == "rush_hour" and row["focus_ordering"] == "True" for row in reversals)
    summary = json.loads((ANALYSIS / "reversal_summary.json").read_text(encoding="utf-8"))
    assert summary["common_terminal_rank1"]["n_edges"] == 16
    assert summary["common_terminal_rank2"]["n_edges"] == 12
    focus = {row["origin"]: row for row in summary["focus_pairs"]}
    assert focus["1499520914"]["n_reversals"] == 10
    assert focus["38503001"]["n_reversals"] == 10
    assert focus["1499530971"]["n_reversals"] == 10
    assert focus["579550540"]["n_reversals"] == 10
    assert focus["-511813252"]["n_reversals"] == 1
    assert focus["1499542735"]["n_reversals"] == 0


def test_traffic_realization_unit_and_rounding():
    traffic = json.loads((ANALYSIS / "traffic_summary.json").read_text(encoding="utf-8"))
    assert traffic["original_direct50"]["normal"]["n_both"] == 22
    assert traffic["original_direct50"]["rush_hour"]["n_both"] == 10
    assert round(100 * traffic["unmatched"]["mean_normal"], 2) == 52.73
    assert round(100 * traffic["unmatched"]["mean_rush"], 2) == 64.76
    assert round(100 * traffic["unmatched"]["difference"], 2) == 12.03
    assert traffic["n_matched_origins"] == 21
    assert traffic["supports_consistent_condition_ordering"] is False
    rounding = json.loads((ANALYSIS / "rounding_summary.json").read_text(encoding="utf-8"))
    assert rounding["n_lost_ranks"] == 31
    assert rounding["n_lost_first"] == 15
    assert rounding["n_lost_second"] == 16
    assert round(rounding["median_reduction_from_unrounded_medians_pct"], 2) == 89.35
    assert rounding["n_grouped_deadline_feasible"] == 31
