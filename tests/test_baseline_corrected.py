"""STEP 01 regressions: horizon separation, identity checks, timing accounting."""

from __future__ import annotations

from time import perf_counter_ns
from unittest.mock import patch

import pytest

from dart_ev.baseline_corrected import (
    compression_panel, multi_k_analysis, old_versus_corrected, origin_scaling_audit)
from dart_ev.release_figures import compression_stats, compression_stats_legacy_mixed, package2_rows
from dart_ev.realism.package2_campaign import origin_scaling_job
from dart_ev.realism.service_adapters import ExactAdapter


def test_compression_horizons_not_mixed():
    rows = package2_rows()
    principal = compression_stats(rows, budget_s=300)
    sensitivity = compression_stats(rows, budget_s=600)
    legacy = compression_stats_legacy_mixed(rows)

    assert principal[3]["n"] == 6
    assert principal[10]["n"] == 6
    assert principal[25]["n"] == 6
    assert principal[50]["n"] == 6
    assert principal[100]["n"] == 6
    assert set(sensitivity) == {3, 25}
    assert sensitivity[3]["n"] == 3
    assert sensitivity[25]["n"] == 3

    # Sealed historical mixed counts for S in {3,25}.
    assert legacy[3]["n"] == 9
    assert legacy[25]["n"] == 9
    assert legacy[100]["n"] == 6

    # Reference reductions (tolerance on float medians).
    assert abs(principal[25]["reduction"] - 0.379719) < 1e-5
    assert abs(sensitivity[25]["reduction"] - 0.786986) < 1e-5
    assert abs(principal[100]["reduction"] - 0.787632) < 1e-5
    assert abs(sensitivity[3]["reduction"] - 0.000135) < 1e-6

    # Mixing detector: legacy n mixes horizons for S=25; corrected principal does not.
    assert principal[25]["n"] != legacy[25]["n"]
    assert compression_panel(rows, budget_s=300)["by_S"]["25"]["n_rows"] == 6
    assert compression_panel(rows, budget_s=600)["by_S"]["25"]["n_rows"] == 3


def test_compression_panel_matches_helper_and_rejects_cross_horizon_equality():
    rows = package2_rows()
    panel300 = compression_panel(rows, budget_s=300)
    helper300 = compression_stats(rows, budget_s=300)
    for S, block in panel300["by_S"].items():
        assert block["n_rows"] == helper300[int(S)]["n"]
        assert abs(block["label_reduction_median_over_rows"] - helper300[int(S)]["reduction"]) < 1e-12
    # Distinct horizons must not share the S=25 reduction.
    assert abs(
        panel300["by_S"]["25"]["label_reduction_median_over_rows"]
        - compression_panel(rows, budget_s=600)["by_S"]["25"]["label_reduction_median_over_rows"]
    ) > 0.3
    assert all(
        block["reduction_equals_1_minus_Lk_over_La_all_rows"]
        for block in panel300["by_S"].values()
    )


def test_old_versus_corrected_exposes_sealed_defect():
    comparison = old_versus_corrected()
    assert comparison["25"]["sealed_summary"]["n"] == 9
    assert comparison["25"]["corrected_300s"]["n"] == 6
    assert comparison["25"]["corrected_600s"]["n"] == 3
    assert comparison["100"]["corrected_600s"] is None


def test_multi_k_available_values():
    analysis = multi_k_analysis()
    assert set(analysis["available_k"]) >= {1, 2, 3, 5, 10, 25}
    # k=25 only present where protocol requested it (not every S/horizon).
    assert "2" in analysis["by_budget_s"]["300"]["100"]["by_k"]
    assert analysis["by_budget_s"]["300"]["3"]["by_k"]["2"]["label_reduction_median"] == 0.0


def test_origin_scaling_audit_marks_requires_rerun():
    audit = origin_scaling_audit()
    assert audit["jobs_ok"] == 18
    assert audit["demand_timing_status"] == "REQUIRES_RERUN"
    assert audit["threshold_comparisons_executed_in_deposit"] == 0
    assert audit["index_topk_timings_status"] == "USABLE"


def test_exact_adapter_prep_ms_is_internal_only():
    """Document the timing boundary: _prep_ms is set inside ExactAdapter.__init__."""
    class FakeDemand:
        def __init__(self, graph, k):
            pass

        def labels(self, source):
            return []

    with patch("dart_ev.realism.service_adapters.DemandDrivenBackward", FakeDemand):
        started = perf_counter_ns()
        adapter = ExactAdapter("demand-driven", object(), 2)
        wall = (perf_counter_ns() - started) / 1e6
    assert adapter._prep_ms >= 0
    assert wall + 1e-3 >= adapter._prep_ms


def test_origin_scaling_job_does_not_double_count_prep():
    """Synthetic timing: wall(prep+query)+prep would exceed prep+query if bug returns."""
    recorded = {}

    class FakeReply:
        def __init__(self, thresholds):
            self.thresholds = thresholds

    class FakeAdapter:
        def __init__(self, method, graph, k, **kwargs):
            self.method = method
            self._prep_ms = 40.0
            self._index = kwargs.get("existing_index")

        @classmethod
        def wrap_index(cls, method, index, k, **kwargs):
            return cls(method, index.graph if hasattr(index, "graph") else None, k, existing_index=index)

        def rank_thresholds(self, source, witnesses=False):
            return FakeReply([{"site": "s", "threshold_wh": 1.0}])

    class FakeIndex:
        graph = type("G", (), {"states": [1], "arcs": [1]})()
        rows = [[1]]

    class FakeRepair:
        index = FakeIndex()
        sources = {"o1": "src1"}

    fake_built = {
        "graph": object(),
        "sources": {"o1": "src1"},
        "states": 1,
        "arcs": 1,
    }

    def fake_query(index, sources, method, k):
        return {"o1": [1.0]}, 1.0, None

    ctx = {
        "protocol": {"hypothetical_sites": {"placement_seeds": [1]}},
        "fit": None, "config": None, "vehicle": None, "limits": None, "topology": {},
    }

    with patch("dart_ev.realism.package2_campaign._site_topology",
               return_value=(object(), {"placement_seed": 1, "site_ids": ["curated/a"], "total": 1})), \
         patch("dart_ev.realism.package2_campaign.topology_with_origins", return_value=object()), \
         patch("dart_ev.realism.package2_campaign.OnlineFootprint", return_value=object()), \
         patch("dart_ev.realism.package2_campaign.make_field", return_value=object()), \
         patch("dart_ev.realism.package2_campaign.OnlineIndex", return_value=FakeRepair()), \
         patch("dart_ev.realism.package2_campaign._query_maintained", side_effect=fake_query), \
         patch("dart_ev.realism.package2_campaign.build_graph_only", return_value=fake_built), \
         patch("dart_ev.realism.package2_campaign.ExactAdapter", FakeAdapter), \
         patch("dart_ev.realism.package2_campaign.label_stats",
               return_value={"total_labels": 0, "nonempty_rows": 0, "registered_states": 0,
                             "S_x": {"min": 0, "median": 0, "p90": 0, "max": 0, "mean": 0}}), \
         patch("dart_ev.realism.package2_campaign._peak_mib", return_value=1.0), \
         patch("dart_ev.realism.package2_campaign._ms", side_effect=[100.0, 50.0, 10.0]):
        # cold_ms=100, graph_ms=50, query_ms=10; prep=40 => prep_query should be 50 not 60
        result = origin_scaling_job(ctx, ["o1"], 300, 5, 2, 0)

    recorded["result"] = result
    assert result["status"] == "ok"
    assert result["demand_prep_ms"] == 40.0
    assert result["demand_query_ms"] == 10.0
    assert result["demand_prep_query_ms"] == pytest.approx(50.0)
    assert result["threshold_comparisons_executed"] == 1
    assert result["threshold_mismatch_spots"] == 0
    # Double-count bug would have produced 10 + 40 + 40 = 90 or wall+prep.
    assert result["demand_prep_query_ms"] != pytest.approx(90.0)
