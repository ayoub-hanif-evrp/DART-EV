"""Stage 5 estimator and horizon semantics."""
from __future__ import annotations

import math
import tempfile
from pathlib import Path

import pytest

from dart_ev.network.graph import NetworkGraph
from dart_ev.stage5.estimators import (
    EstimatorId,
    F5Field,
    estimate_f1,
    estimate_f4,
    estimate_f6,
    estimate_path,
    route_edges_for_estimate,
)
from dart_ev.stage5.horizon import HorizonMetadata, parse_edgedata_with_horizon
from dart_ev.stage5.vehroute_parse import BackgroundTraversalIndex, parse_vehroute_traversals
from dart_ev.traffic.costs import EdgeCostModel, IntervalRecord


def _write_edgedata(path: Path, intervals: list[tuple[int, int, dict[str, dict]]]) -> None:
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<data>"]
    for begin, end, edges in intervals:
        lines.append(f'  <interval begin="{begin}" end="{end}">')
        for eid, att in edges.items():
            parts = [f'id="{eid}"']
            for k, v in att.items():
                parts.append(f'{k}="{v}"')
            lines.append(f'    <edge {" ".join(parts)}/>')
        lines.append("  </interval>")
    lines.append("</data>")
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_vehroute(path: Path, body: str) -> None:
    path.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<routes>\n{body}\n</routes>',
        encoding="utf-8",
    )


def _cost_from_bins(tiny_graph: NetworkGraph, bins: dict) -> EdgeCostModel:
    table: dict[int, dict[str, IntervalRecord]] = {}
    for begin, edges in bins.items():
        table[begin] = {}
        for eid, rec in edges.items():
            table[begin][eid] = IntervalRecord(
                begin=int(rec.get("begin", begin)),
                end=int(rec.get("end", begin + 60)),
                traveltime=float(rec["traveltime"]),
                sampled_seconds=float(rec.get("sampledSeconds", 10.0)),
                speed=float(rec.get("speed", float("nan"))),
            )
    return EdgeCostModel(tiny_graph, interval_table=table, bin_seconds=60)


def test_empty_bins_persisted_with_horizon(tmp_path):
    cfg_horizon = HorizonMetadata(
        configured_begin_s=0,
        configured_end_s=180,
        bin_seconds=60,
        persist_empty_bins=True,
    )
    # Only first bin has traffic; second empty; third not in file
    _write_edgedata(
        tmp_path / "ed.xml",
        [(0, 60, {"e1": {"traveltime": "40", "sampledSeconds": "5", "speed": "25"}})],
    )
    table, meta = parse_edgedata_with_horizon(tmp_path / "ed.xml", horizon=cfg_horizon)
    assert 0 in table and 60 in table and 120 in table
    assert table[60] == {}
    assert meta.last_positive_sample_begin_s == 0.0
    assert meta.effective_censor_horizon_s == 180.0
    assert meta.observed_cost_horizon_end_s == 60.0


def test_f1_stale_and_future_causality(tiny_graph):
    bins = {
        0: {
            "e1": {
                "traveltime": 30.0,
                "sampledSeconds": 20.0,
                "begin": 0,
                "end": 60,
            }
        }
    }
    cost = _cost_from_bins(tiny_graph, bins)
    # t0=60: interval [0,60) complete → causal OK
    snap = cost.build_snapshot(60, max_age_s=300)
    tt, imp, _ = snap.travel_time("e1", tiny_graph.edges["e1"].free_flow_time_s)
    assert math.isclose(tt, 30.0)
    assert not imp
    # t0=400: stale (>300s age) → free-flow imputed in F1
    est = estimate_f1(cost, ["e1"], 400.0, max_age_s=300.0)
    assert est.edges[0].imputed
    assert math.isclose(est.edges[0].travel_time_s, tiny_graph.edges["e1"].free_flow_time_s)
    # Future bin must not affect snapshot at t0=30
    bins2 = dict(bins)
    bins2[120] = {"e1": {"traveltime": 1.0, "sampledSeconds": 10.0, "begin": 120, "end": 180}}
    cost2 = _cost_from_bins(tiny_graph, bins2)
    est2 = estimate_f1(cost2, ["e1"], 60.0, max_age_s=300.0)
    assert math.isclose(est2.edges[0].travel_time_s, 30.0)
    est_future = estimate_f1(cost2, ["e1"], 30.0, max_age_s=300.0)
    assert est_future.edges[0].imputed


def test_f4_n0_fallback_free_flow(tiny_graph):
    bg = BackgroundTraversalIndex(by_edge={})
    est = estimate_f4(tiny_graph, bg, ["e2"], t0=1000.0, window_s=300.0)
    ff = tiny_graph.edges["e2"].free_flow_time_s
    assert est.edges[0].imputed
    assert est.edges[0].support_n == 0
    assert math.isclose(est.total_time_s, ff)


def test_f6_missing_q_uses_historical(tmp_path, tiny_graph):
    bins = {0: {"e1": {"traveltime": 50.0, "sampledSeconds": 0.0, "begin": 0, "end": 60}}}
    cost = _cost_from_bins(tiny_graph, bins)
    f5 = F5Field(
        cells={("normal", "e1", 0): (80.0, 5, 2, "bin")},
        min_obs=3,
    )
    est = estimate_f6(
        cost,
        tiny_graph,
        f5,
        ["e1"],
        t0=30.0,
        regime="normal",
        lambda_veh_s=50.0,
        theta_s=180.0,
    )
    assert est.edges[0].weight == 0.0
    assert math.isclose(est.edges[0].travel_time_s, 80.0)


def test_origin_edge_inclusion():
    edges = route_edges_for_estimate(["e2", "e3"], origin_edge="e1")
    assert edges[0] == "e1"
    assert edges == ["e1", "e2", "e3"]
    # Already includes origin — no duplicate
    edges2 = route_edges_for_estimate(["e1", "e2"], origin_edge="e1")
    assert edges2 == ["e1", "e2"]


def test_f5_fallback_chain(tiny_graph):
    ff = tiny_graph.edges["e1"].free_flow_time_s
    f5 = F5Field(
        cells={},
        pooled={("normal", "e1"): (55.0, 4, 2)},
        min_obs=3,
    )
    tt, imp, level, n = f5.lookup("normal", "e1", 1500.0, ff)
    assert level == "pooled_edge_regime"
    assert math.isclose(tt, 55.0)
    assert imp
    assert n == 4
    f5_empty = F5Field(cells={}, pooled={}, min_obs=3)
    tt2, imp2, level2, _ = f5_empty.lookup("normal", "e1", 0.0, ff)
    assert level2 == "free_flow"
    assert imp2
    assert math.isclose(tt2, ff)


def test_vehroute_excludes_teleport_and_partial(tmp_path):
    _write_vehroute(
        tmp_path / "vr.xml",
        """
  <vehicle id="ok" depart="0" wasTeleported="false">
    <route edges="e1 e2 e3" exitTimes="10 25 40"/>
  </vehicle>
  <vehicle id="bad" depart="0" wasTeleported="true">
    <route edges="e1 e2" exitTimes="5 20"/>
  </vehicle>
  <vehicle id="part" depart="0" wasTeleported="false">
    <route edges="e1 e2" exitTimes="8"/>
  </vehicle>
  <vehicle id="unknown" depart="0">
    <route edges="e1 e2 e3" exitTimes="10 25 40"/>
  </vehicle>
""",
    )
    obs, summary = parse_vehroute_traversals(tmp_path / "vr.xml")
    assert summary.n_valid_traversals == 1
    assert summary.n_excluded_teleport >= 2
    assert summary.n_excluded_partial >= 1
    assert summary.n_excluded_unknown_teleport == 3
    assert [row.edge_id for row in obs] == ["e2"]


def test_f6_ablations(tiny_graph):
    bins = {
        0: {
            "e1": {
                "traveltime": 40.0,
                "sampledSeconds": 100.0,
                "begin": 0,
                "end": 60,
                "speed": 25.0,
            }
        }
    }
    cost = _cost_from_bins(tiny_graph, bins)
    f5 = F5Field(cells={("normal", "e1", 0): (70.0, 5, 2, "bin")})
    t0 = 60.0
    base = estimate_f6(
        cost, tiny_graph, f5, ["e1"], t0=t0, regime="normal", lambda_veh_s=50.0, theta_s=180.0,
        max_age_s=300.0,
    )
    f5only = estimate_path(
        EstimatorId.F5_ONLY,
        graph=tiny_graph,
        cost=cost,
        edges=["e1"],
        t0=t0,
        regime="normal",
        f5_field=f5,
    )
    assert math.isclose(f5only.total_time_s, 70.0)
    support = estimate_path(
        EstimatorId.F6_SUPPORT_ONLY,
        graph=tiny_graph,
        cost=cost,
        edges=["e1"],
        t0=t0,
        regime="normal",
        f5_field=f5,
    )
    assert support.edges[0].weight is not None and support.edges[0].weight > 0
    assert support.total_time_s != f5only.total_time_s or base.total_time_s != f5only.total_time_s
