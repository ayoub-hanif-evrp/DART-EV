"""Stage 5 travel-time estimators F0–F6 on fixed routes."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import numpy as np

from dart_ev.network.graph import NetworkGraph
from dart_ev.stage4.speed_integrate import traverse_speed_integrated
from dart_ev.stage5.horizon import HorizonMetadata, horizon_from_config, load_stage5_config
from dart_ev.stage5.vehroute_parse import BackgroundTraversalIndex
from dart_ev.traffic.costs import EdgeCostModel, ForecastSnapshot, IntervalRecord


class EstimatorId(str, Enum):
    F0 = "F0"
    F1 = "F1"
    F2 = "F2"
    F3 = "F3"
    F4 = "F4"
    F5 = "F5"
    F6 = "F6"
    F6_SUPPORT_ONLY = "F6_support_only"
    F6_AGE_ONLY = "F6_age_only"
    F5_ONLY = "F5_only"


@dataclass
class EdgeEstimate:
    edge_id: str
    travel_time_s: float
    imputed: bool
    source: str
    support_n: int | None = None
    weight: float | None = None
    observation_tt_s: float | None = None
    historical_tt_s: float | None = None
    free_flow_s: float | None = None
    age_s: float | None = None
    q_vehicle_s: float | None = None


@dataclass
class PathEstimate:
    estimator: str
    total_time_s: float
    edges: list[EdgeEstimate]
    status: str = "ok"
    imputed_fraction: float = 0.0
    regime: str | None = None
    t0: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "estimator": self.estimator,
            "total_time_s": self.total_time_s,
            "status": self.status,
            "imputed_fraction": self.imputed_fraction,
            "regime": self.regime,
            "t0": self.t0,
            "edges": [
                {
                    "edge_id": e.edge_id,
                    "travel_time_s": e.travel_time_s,
                    "imputed": e.imputed,
                    "source": e.source,
                    "support_n": e.support_n,
                    "weight": e.weight,
                    "observation_tt_s": e.observation_tt_s,
                    "historical_tt_s": e.historical_tt_s,
                    "free_flow_s": e.free_flow_s,
                    "age_s": e.age_s,
                    "q_vehicle_s": e.q_vehicle_s,
                }
                for e in self.edges
            ],
        }


@dataclass
class F5Field:
    """Immutable historical expected travel-time field."""

    bin_seconds: int = 300
    min_obs: int = 3
    version: str = "f5_v1"
    # (regime, edge_id, bin_begin) -> (mean_tt, n_obs, n_seeds, fallback_level)
    cells: dict[tuple[str, str, int], tuple[float, int, int, str]] = field(default_factory=dict)
    # (regime, edge_id) pooled
    pooled: dict[tuple[str, str], tuple[float, int, int]] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> F5Field:
        data = json.loads(path.read_text(encoding="utf-8"))
        cells: dict[tuple[str, str, int], tuple[float, int, int, str]] = {}
        for row in data.get("cells", []):
            key = (str(row["regime"]), str(row["edge_id"]), int(row["bin_begin_s"]))
            cells[key] = (
                float(row["mean_tt_s"]),
                int(row["n_obs"]),
                int(row.get("n_seeds", 1)),
                str(row.get("fallback", "bin")),
            )
        pooled: dict[tuple[str, str], tuple[float, int, int]] = {}
        for row in data.get("pooled", []):
            key = (str(row["regime"]), str(row["edge_id"]))
            pooled[key] = (float(row["mean_tt_s"]), int(row["n_obs"]), int(row.get("n_seeds", 1)))
        return cls(
            bin_seconds=int(data.get("bin_seconds", 300)),
            min_obs=int(data.get("min_obs", 3)),
            version=str(data.get("version", "f5_v1")),
            cells=cells,
            pooled=pooled,
            provenance=data.get("provenance", {}),
        )

    def lookup(self, regime: str, edge_id: str, t0: float, free_flow_s: float) -> tuple[float, bool, str, int]:
        """Return (tt, imputed, fallback_level, support_n)."""
        bin_begin = int((t0 // self.bin_seconds) * self.bin_seconds)
        key = (regime, edge_id, bin_begin)
        if key in self.cells:
            mean_tt, n, _seeds, level = self.cells[key]
            if n >= self.min_obs and math.isfinite(mean_tt) and mean_tt > 0:
                return mean_tt, False, level, n
        pkey = (regime, edge_id)
        if pkey in self.pooled:
            mean_tt, n, _seeds = self.pooled[pkey]
            if n >= self.min_obs and math.isfinite(mean_tt) and mean_tt > 0:
                return mean_tt, True, "pooled_edge_regime", n
        return free_flow_s, True, "free_flow", 0


def route_edges_for_estimate(
    edges: list[str],
    *,
    origin_edge: str | None = None,
    cfg: dict[str, Any] | None = None,
) -> list[str]:
    """Apply Stage 5 endpoint convention (include origin edge in path sum)."""
    cfg = cfg or load_stage5_config()
    ep = cfg.get("endpoint_convention", {})
    include_origin = bool(ep.get("include_origin_edge_in_sumo_route", True))
    if not edges:
        return list(edges)
    if include_origin and origin_edge and edges[0] != origin_edge:
        return [origin_edge] + list(edges)
    return list(edges)


def _free_flow_tt(graph: NetworkGraph, edge_id: str) -> float:
    meta = graph.edges.get(edge_id)
    if meta is None:
        return float("nan")
    return float(meta.free_flow_time_s)


def _median(vals: list[float]) -> float:
    if not vals:
        return float("nan")
    return float(np.median(np.asarray(vals, dtype=float)))


def estimate_f0(
    graph: NetworkGraph,
    edges: list[str],
    *,
    origin_edge: str | None = None,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    leg_rows: list[EdgeEstimate] = []
    total = 0.0
    for eid in path:
        ff = _free_flow_tt(graph, eid)
        if not math.isfinite(ff) or ff <= 0:
            return PathEstimate(EstimatorId.F0.value, float("nan"), [], status=f"unknown_edge:{eid}")
        leg_rows.append(EdgeEstimate(eid, ff, False, "free_flow", free_flow_s=ff))
        total += ff
    return PathEstimate(EstimatorId.F0.value, total, leg_rows)


def estimate_f1(
    cost: EdgeCostModel,
    edges: list[str],
    t0: float,
    *,
    max_age_s: float = 300.0,
    origin_edge: str | None = None,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    snap = cost.build_snapshot(t0, max_age_s=max_age_s)
    leg_rows: list[EdgeEstimate] = []
    total = 0.0
    imp_time = 0.0
    for eid in path:
        meta = cost.graph.edges.get(eid)
        if meta is None:
            return PathEstimate(EstimatorId.F1.value, float("nan"), leg_rows, status=f"unknown_edge:{eid}", t0=t0)
        tt, imp, rec = snap.travel_time(eid, meta.free_flow_time_s)
        age = (t0 - rec.end) if rec is not None else None
        leg_rows.append(
            EdgeEstimate(
                eid,
                tt,
                imp,
                "F1_causal_snapshot",
                free_flow_s=meta.free_flow_time_s,
                age_s=age,
                q_vehicle_s=rec.sampled_seconds if rec is not None else None,
                observation_tt_s=None if imp else tt,
            )
        )
        total += tt
        if imp:
            imp_time += tt
    imp_frac = imp_time / total if total > 0 else 0.0
    return PathEstimate(EstimatorId.F1.value, total, leg_rows, imputed_fraction=imp_frac, t0=t0)


def estimate_f2(
    cost: EdgeCostModel,
    edges: list[str],
    t0: float,
    *,
    horizon: HorizonMetadata | None = None,
    origin_edge: str | None = None,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    hz = (horizon.effective_censor_horizon_s if horizon else None) or cost.horizon_end_s()
    trav = cost.traverse(path, t0, mode="realized", horizon_s=hz, censor_beyond_horizon=True)
    leg_rows = [
        EdgeEstimate(
            leg.edge_id,
            leg.travel_time_s,
            leg.imputed,
            leg.source,
            age_s=leg.observation_age_s,
        )
        for leg in trav.legs
    ]
    return PathEstimate(
        EstimatorId.F2.value,
        trav.total_time_s,
        leg_rows,
        status=trav.status,
        imputed_fraction=trav.imputed_fraction,
        t0=t0,
    )


def estimate_f3(
    cost: EdgeCostModel,
    graph: NetworkGraph,
    edges: list[str],
    t0: float,
    *,
    horizon: HorizonMetadata | None = None,
    origin_edge: str | None = None,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    hz = (horizon.effective_censor_horizon_s if horizon else None) or cost.horizon_end_s()
    trav = traverse_speed_integrated(cost, graph, path, t0, horizon_s=hz)
    leg_rows = [
        EdgeEstimate(leg.edge_id, leg.travel_time_s, leg.imputed, leg.source)
        for leg in trav.legs
    ]
    return PathEstimate(
        EstimatorId.F3.value,
        trav.total_time_s,
        leg_rows,
        status=trav.status,
        imputed_fraction=trav.imputed_fraction,
        t0=t0,
    )


def estimate_f4(
    graph: NetworkGraph,
    background: BackgroundTraversalIndex,
    edges: list[str],
    t0: float,
    *,
    window_s: float = 300.0,
    prior_n: float = 3.0,
    origin_edge: str | None = None,
    regime: str | None = None,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    leg_rows: list[EdgeEstimate] = []
    total = 0.0
    imp_time = 0.0
    for eid in path:
        ff = _free_flow_tt(graph, eid)
        completed = background.completed_in_window(eid, t0=t0, window_s=window_s)
        n = len(completed)
        if n == 0:
            leg_rows.append(
                EdgeEstimate(eid, ff, True, "F4_free_flow_n0", support_n=0, free_flow_s=ff)
            )
            total += ff
            imp_time += ff
            continue
        med = _median([c.duration_s for c in completed])
        w = n / (n + prior_n)
        tau = w * med + (1.0 - w) * ff
        leg_rows.append(
            EdgeEstimate(
                eid,
                tau,
                False,
                "F4_background_median",
                support_n=n,
                weight=w,
                observation_tt_s=med,
                free_flow_s=ff,
            )
        )
        total += tau
    imp_frac = imp_time / total if total > 0 else 0.0
    return PathEstimate(
        EstimatorId.F4.value,
        total,
        leg_rows,
        imputed_fraction=imp_frac,
        regime=regime,
        t0=t0,
    )


def _f6_observation_at_t0(
    cost: EdgeCostModel,
    edge_id: str,
    t0: float,
    max_age_s: float,
) -> tuple[float | None, float, float | None, IntervalRecord | None]:
    """Latest completed interval with end<=t0 and age<=max_age_s."""
    meta = cost.graph.edges.get(edge_id)
    if meta is None:
        return None, 0.0, None, None
    best: IntervalRecord | None = None
    for begin in reversed(cost._bin_starts):
        rec = cost.intervals[begin].get(edge_id)
        if rec is None:
            continue
        if rec.end > t0:
            continue
        if not rec.valid or rec.sampled_seconds <= 0:
            continue
        age = t0 - rec.end
        if age > max_age_s:
            continue
        if best is None or rec.end > best.end:
            best = rec
    if best is None:
        return None, 0.0, None, None
    age = t0 - best.end
    if best.speed > 1e-6 and math.isfinite(best.speed):
        o = meta.length_m / best.speed
    elif best.traveltime > 0 and math.isfinite(best.traveltime):
        o = float(best.traveltime)
    else:
        o = meta.free_flow_time_s
    q = float(best.sampled_seconds)
    return o, q, age, best


def estimate_f5(
    graph: NetworkGraph,
    field: F5Field,
    edges: list[str],
    t0: float,
    *,
    regime: str,
    origin_edge: str | None = None,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    leg_rows: list[EdgeEstimate] = []
    total = 0.0
    imp_time = 0.0
    for eid in path:
        ff = _free_flow_tt(graph, eid)
        tt, imp, level, n = field.lookup(regime, eid, t0, ff)
        leg_rows.append(
            EdgeEstimate(
                eid,
                tt,
                imp,
                f"F5_{level}",
                support_n=n,
                historical_tt_s=tt if not imp or level != "free_flow" else None,
                free_flow_s=ff,
            )
        )
        total += tt
        if imp:
            imp_time += tt
    return PathEstimate(
        EstimatorId.F5.value,
        total,
        leg_rows,
        imputed_fraction=imp_time / total if total > 0 else 0.0,
        regime=regime,
        t0=t0,
    )


def f6_edge_travel_time(
    cost: EdgeCostModel,
    graph: NetworkGraph,
    field: F5Field,
    edge_id: str,
    t0: float,
    *,
    regime: str,
    lambda_veh_s: float = 50.0,
    theta_s: float = 180.0,
    max_age_s: float = 300.0,
    variant: EstimatorId = EstimatorId.F6,
) -> float:
    """Single-edge F6 cost for routing (fast path for RCSP)."""
    ff = _free_flow_tt(graph, edge_id)
    h, _, _, _ = field.lookup(regime, edge_id, t0, ff)
    o, q, age, rec = _f6_observation_at_t0(cost, edge_id, t0, max_age_s)
    w = 0.0
    if variant == EstimatorId.F5_ONLY:
        w = 0.0
    elif variant == EstimatorId.F6_AGE_ONLY:
        if o is not None and q > 0 and rec is not None and rec.valid:
            w = math.exp(-(age or 0.0) / theta_s) if theta_s > 0 else 0.0
    elif variant == EstimatorId.F6_SUPPORT_ONLY:
        if o is not None and q > 0:
            w = q / (q + lambda_veh_s) if lambda_veh_s >= 0 else 0.0
    else:
        if o is not None and q > 0 and rec is not None and rec.valid:
            support_w = q / (q + lambda_veh_s) if lambda_veh_s >= 0 else 0.0
            age_w = math.exp(-(age or 0.0) / theta_s) if theta_s > 0 else 0.0
            w = support_w * age_w
    if w <= 0.0 or o is None or not math.isfinite(o) or o <= 0:
        return float(h)
    return float(w * o + (1.0 - w) * h)


def estimate_f6(
    cost: EdgeCostModel,
    graph: NetworkGraph,
    field: F5Field,
    edges: list[str],
    t0: float,
    *,
    regime: str,
    lambda_veh_s: float = 50.0,
    theta_s: float = 180.0,
    max_age_s: float = 300.0,
    origin_edge: str | None = None,
    variant: EstimatorId = EstimatorId.F6,
) -> PathEstimate:
    path = route_edges_for_estimate(edges, origin_edge=origin_edge)
    leg_rows: list[EdgeEstimate] = []
    total = 0.0
    imp_time = 0.0

    for eid in path:
        ff = _free_flow_tt(graph, eid)
        h, h_imp, h_level, h_n = field.lookup(regime, eid, t0, ff)
        o, q, age, rec = _f6_observation_at_t0(cost, eid, t0, max_age_s)

        w = 0.0
        src = "F6"
        if variant == EstimatorId.F5_ONLY:
            w = 0.0
            src = "F5_only"
        elif variant == EstimatorId.F6_AGE_ONLY:
            if o is not None and q > 0 and rec is not None and rec.valid:
                w = math.exp(-(age or 0.0) / theta_s) if theta_s > 0 else 0.0
            src = "F6_age_only"
        elif variant == EstimatorId.F6_SUPPORT_ONLY:
            if o is not None and q > 0:
                w = q / (q + lambda_veh_s) if lambda_veh_s >= 0 else 0.0
            src = "F6_support_only"
        else:
            if o is not None and q > 0 and rec is not None and rec.valid:
                support_w = q / (q + lambda_veh_s) if lambda_veh_s >= 0 else 0.0
                age_w = math.exp(-(age or 0.0) / theta_s) if theta_s > 0 else 0.0
                w = support_w * age_w
            src = "F6"

        if w <= 0.0 or o is None or not math.isfinite(o) or o <= 0:
            tau = h
            imp = h_imp
            leg_rows.append(
                EdgeEstimate(
                    eid,
                    tau,
                    imp,
                    f"{src}_historical",
                    weight=0.0,
                    historical_tt_s=h,
                    free_flow_s=ff,
                    age_s=age,
                    q_vehicle_s=q if q > 0 else 0.0,
                    support_n=h_n,
                )
            )
            if imp:
                imp_time += tau
        else:
            tau = w * o + (1.0 - w) * h
            leg_rows.append(
                EdgeEstimate(
                    eid,
                    tau,
                    False,
                    src,
                    weight=w,
                    observation_tt_s=o,
                    historical_tt_s=h,
                    free_flow_s=ff,
                    age_s=age,
                    q_vehicle_s=q,
                    support_n=h_n,
                )
            )
        total += tau

    return PathEstimate(
        variant.value,
        total,
        leg_rows,
        imputed_fraction=imp_time / total if total > 0 else 0.0,
        regime=regime,
        t0=t0,
    )


def estimate_path(
    estimator: EstimatorId | str,
    *,
    graph: NetworkGraph,
    cost: EdgeCostModel | None = None,
    edges: list[str],
    t0: float,
    regime: str = "normal",
    origin_edge: str | None = None,
    horizon: HorizonMetadata | None = None,
    background: BackgroundTraversalIndex | None = None,
    f5_field: F5Field | None = None,
    cfg: dict[str, Any] | None = None,
    f6_lambda: float | None = None,
    f6_theta: float | None = None,
) -> PathEstimate:
    cfg = cfg or load_stage5_config()
    est = cfg.get("estimators", {})
    traffic = cfg.get("traffic", {})
    max_age = float(traffic.get("causal_max_observation_age_s", 300))
    eid = EstimatorId(estimator) if not isinstance(estimator, EstimatorId) else estimator

    if eid == EstimatorId.F0:
        return estimate_f0(graph, edges, origin_edge=origin_edge)
    if cost is None:
        return PathEstimate(str(eid), float("nan"), [], status="missing_cost_model", t0=t0)

    if eid == EstimatorId.F1:
        return estimate_f1(cost, edges, t0, max_age_s=max_age, origin_edge=origin_edge)
    if eid == EstimatorId.F2:
        return estimate_f2(cost, edges, t0, horizon=horizon, origin_edge=origin_edge)
    if eid == EstimatorId.F3:
        return estimate_f3(cost, graph, edges, t0, horizon=horizon, origin_edge=origin_edge)
    if eid == EstimatorId.F4:
        if background is None:
            return PathEstimate(str(eid), float("nan"), [], status="missing_background_index", t0=t0)
        return estimate_f4(
            graph,
            background,
            edges,
            t0,
            window_s=float(est.get("F4_window_s", 300)),
            prior_n=float(est.get("F4_prior_n", 3)),
            origin_edge=origin_edge,
            regime=regime,
        )
    if eid in (EstimatorId.F5, EstimatorId.F5_ONLY):
        if f5_field is None:
            return PathEstimate(str(eid), float("nan"), [], status="missing_f5_field", t0=t0)
        if eid == EstimatorId.F5_ONLY:
            return estimate_f6(
                cost,
                graph,
                f5_field,
                edges,
                t0,
                regime=regime,
                origin_edge=origin_edge,
                variant=EstimatorId.F5_ONLY,
                max_age_s=max_age,
            )
        return estimate_f5(graph, f5_field, edges, t0, regime=regime, origin_edge=origin_edge)
    if eid in (EstimatorId.F6, EstimatorId.F6_SUPPORT_ONLY, EstimatorId.F6_AGE_ONLY):
        if f5_field is None:
            return PathEstimate(str(eid), float("nan"), [], status="missing_f5_field", t0=t0)
        lam = float(f6_lambda if f6_lambda is not None else est.get("F6_default_lambda_veh_s", 50))
        th = float(f6_theta if f6_theta is not None else est.get("F6_default_theta_s", 180))
        return estimate_f6(
            cost,
            graph,
            f5_field,
            edges,
            t0,
            regime=regime,
            lambda_veh_s=lam,
            theta_s=th,
            max_age_s=max_age,
            origin_edge=origin_edge,
            variant=eid,
        )
    return PathEstimate(str(eid), float("nan"), [], status=f"unknown_estimator:{eid}", t0=t0)