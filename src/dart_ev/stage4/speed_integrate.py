"""Piecewise speed-integrated traversal across consecutive edgeData bins.

Alternative retrospective estimator (predeclared sensitivity): when an edge
entry occurs mid-bin or spans multiple bins, integrate remaining distance at
each bin's observed speed (or free-flow if missing), without division by zero.
Horizon censoring applies. Not used as the primary Gate C evaluator.
"""
from __future__ import annotations

import math
from typing import Any

from dart_ev.network.graph import NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel, IntervalRecord, LegCost, PathTraversal


def _speed_of(rec: IntervalRecord | None, meta_length: float, free_flow_s: float) -> float:
    if rec is not None and math.isfinite(rec.speed) and rec.speed > 1e-6:
        return float(rec.speed)
    if rec is not None and rec.valid and rec.traveltime > 0:
        return meta_length / rec.traveltime
    if free_flow_s > 0:
        return meta_length / free_flow_s
    return 1e-3  # floor to avoid divide-by-zero / infinite loops


def _record_at(cost: EdgeCostModel, edge_id: str, t: float) -> IntervalRecord | None:
    for begin in reversed(cost._bin_starts):
        rec = cost.intervals[begin].get(edge_id)
        if rec is None:
            continue
        if rec.begin <= t < rec.end:
            return rec
    return None


def traverse_speed_integrated(
    cost: EdgeCostModel,
    graph: NetworkGraph,
    edges: list[str],
    depart_t: float,
    *,
    horizon_s: float | None = None,
    max_steps: int = 100_000,
) -> PathTraversal:
    """Integrate remaining distance across bin boundaries using per-bin speed."""
    hz = cost.horizon_end_s() if horizon_s is None else float(horizon_s)
    t = float(depart_t)
    legs: list[LegCost] = []
    total_time = 0.0
    total_dist = 0.0
    imputed_time = 0.0
    n_imp = n_stale = n_obs = 0

    for eid in edges:
        meta = graph.edges.get(eid)
        if meta is None:
            return PathTraversal([], 0.0, 0.0, 1.0, status=f"unknown_edge:{eid}", arrival_t=t)
        if t >= hz:
            return PathTraversal(
                legs,
                total_time,
                total_dist,
                (imputed_time / total_time) if total_time > 0 else 0.0,
                status="censored_horizon",
                arrival_t=t,
                n_imputed_legs=n_imp,
                n_stale_legs=n_stale,
                n_observed_legs=n_obs,
                censored_at_s=t,
            )
        remaining = float(meta.length_m)
        entry = t
        steps = 0
        used_imputed = False
        while remaining > 1e-9 and steps < max_steps:
            steps += 1
            if t >= hz:
                return PathTraversal(
                    legs
                    + [
                        LegCost(
                            eid,
                            entry,
                            hz,
                            hz - entry,
                            meta.length_m,
                            True,
                            "speed_integrated_censored",
                            horizon_crossed=True,
                        )
                    ],
                    total_time + (hz - entry),
                    total_dist + meta.length_m,
                    1.0,
                    status="censored_horizon",
                    arrival_t=hz,
                    n_imputed_legs=n_imp + 1,
                    n_stale_legs=n_stale,
                    n_observed_legs=n_obs,
                    censored_at_s=hz,
                )
            rec = _record_at(cost, eid, t)
            if rec is None or not rec.valid:
                used_imputed = True
                # free-flow for remainder of this micro-step until next bin boundary or finish
                bin_end = hz
                if cost._bin_starts:
                    # next bin start after t
                    nxt = [b for b in cost._bin_starts if b > t]
                    bin_end = float(nxt[0]) if nxt else hz
                spd = _speed_of(None, meta.length_m, meta.free_flow_time_s)
            else:
                bin_end = float(rec.end)
                spd = _speed_of(rec, meta.length_m, meta.free_flow_time_s)
                if abs(spd - (meta.length_m / meta.free_flow_time_s if meta.free_flow_time_s else spd)) < 1e-12 and not rec.valid:
                    used_imputed = True
            dt_cap = max(bin_end - t, 1e-9)
            dist_cap = spd * dt_cap
            if dist_cap >= remaining:
                dt = remaining / spd
                t += dt
                remaining = 0.0
            else:
                remaining -= dist_cap
                t = bin_end
        if steps >= max_steps:
            return PathTraversal(legs, total_time, total_dist, 1.0, status="speed_integrate_step_cap", arrival_t=t)
        tt = t - entry
        leg = LegCost(
            eid,
            entry,
            t,
            tt,
            meta.length_m,
            used_imputed,
            "speed_integrated",
        )
        legs.append(leg)
        total_time += tt
        total_dist += meta.length_m
        if used_imputed:
            imputed_time += tt
            n_imp += 1
        else:
            n_obs += 1

    return PathTraversal(
        legs,
        total_time,
        total_dist,
        (imputed_time / total_time) if total_time > 0 else 0.0,
        status="ok",
        arrival_t=t,
        n_imputed_legs=n_imp,
        n_stale_legs=n_stale,
        n_observed_legs=n_obs,
    )


def compare_replay_modes(
    cost: EdgeCostModel,
    graph: NetworkGraph,
    edges: list[str],
    depart_t: float,
    horizon_s: float,
) -> dict[str, Any]:
    seq = cost.traverse(edges, depart_t, mode="realized", horizon_s=horizon_s)
    spd = traverse_speed_integrated(cost, graph, edges, depart_t, horizon_s=horizon_s)
    fro = cost.traverse(edges, depart_t, mode="realized_frozen_departure", censor_beyond_horizon=False)
    return {
        "sequential_s": seq.total_time_s if seq.status == "ok" else float("inf"),
        "sequential_status": seq.status,
        "speed_integrated_s": spd.total_time_s if spd.status == "ok" else float("inf"),
        "speed_integrated_status": spd.status,
        "frozen_departure_s": fro.total_time_s if fro.status == "ok" else float("inf"),
        "frozen_status": fro.status,
        "delta_speed_minus_seq_s": (
            (spd.total_time_s - seq.total_time_s)
            if seq.status == "ok" and spd.status == "ok"
            else float("nan")
        ),
    }
