"""Sequential horizon-aware retrospective replay (Stage 4 corrected evaluator)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from dart_ev.accessibility.rcsp import PathResult
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel, PathTraversal


@dataclass
class ReplayOutcome:
    status: str
    time_s: float
    energy_kwh: float
    arrival_t: float | None
    imputed_fraction: float
    n_observed: int
    n_imputed: int
    n_stale: int
    censored_at_s: float | None
    traversal: PathTraversal | None
    mode: str


def sequential_replay(
    cost: EdgeCostModel,
    graph: NetworkGraph,
    path: PathResult,
    depart_t: float,
    *,
    alpha: float,
    p_aux: float,
    budget_kwh: float,
    horizon_s: float | None = None,
    max_age_s: float | None = 300.0,
    mode: str = "realized",
) -> ReplayOutcome:
    """Chronological edge entry-time replay with optional horizon censoring."""
    if path.status != "ok":
        return ReplayOutcome(
            "infeasible_pred",
            float("inf"),
            float("inf"),
            None,
            1.0,
            0,
            0,
            0,
            None,
            None,
            mode,
        )
    edges = list(path.edges)
    ep = EnergyParams(alpha, p_aux)
    trav = cost.traverse(
        edges,
        float(depart_t),
        mode=mode,
        horizon_s=horizon_s,
        max_age_s=max_age_s,
        censor_beyond_horizon=True,
    )
    if trav.status not in {"ok", "censored_horizon"}:
        return ReplayOutcome(
            trav.status,
            float("inf"),
            float("inf"),
            trav.arrival_t,
            trav.imputed_fraction,
            trav.n_observed_legs,
            trav.n_imputed_legs,
            trav.n_stale_legs,
            trav.censored_at_s,
            trav,
            mode,
        )
    ee = 0.0
    for leg in trav.legs:
        meta = graph.edges[leg.edge_id]
        ee += ep.edge_energy_kwh(meta.length_m, leg.travel_time_s)
    if ee > budget_kwh + 1e-12:
        return ReplayOutcome(
            "energy_violation",
            trav.total_time_s,
            ee,
            trav.arrival_t,
            trav.imputed_fraction,
            trav.n_observed_legs,
            trav.n_imputed_legs,
            trav.n_stale_legs,
            trav.censored_at_s,
            trav,
            mode,
        )
    status = "ok" if trav.status == "ok" else "censored"
    time_s = trav.total_time_s if status == "ok" else float("inf")
    return ReplayOutcome(
        status,
        time_s if status == "ok" else float("inf"),
        ee,
        trav.arrival_t,
        trav.imputed_fraction,
        trav.n_observed_legs,
        trav.n_imputed_legs,
        trav.n_stale_legs,
        trav.censored_at_s,
        trav,
        mode,
    )


def outcome_to_pathresult(out: ReplayOutcome, edges: tuple[str, ...]) -> PathResult:
    st = "ok" if out.status == "ok" else (
        "energy_violation" if out.status == "energy_violation" else "infeasible"
    )
    if out.status == "censored":
        st = "censored"
    return PathResult(edges, out.time_s, out.energy_kwh, st, witness_note=out.mode)


def fixed_pair_metrics(primary: ReplayOutcome, secondary: ReplayOutcome | None) -> dict[str, Any]:
    t1 = primary.time_s if primary.status == "ok" else float("inf")
    t2 = secondary.time_s if secondary and secondary.status == "ok" else float("inf")
    times = [t for t in (t1, t2) if math.isfinite(t)]
    fixed_worst = float(max(times)) if len(times) == 2 else float("inf")
    # Reselection after one-site reveal-before-departure: remaining option time; worst over deletions
    if len(times) == 2:
        reselect_worst = float(max(min(t1, t2), max(t1, t2)))  # = max since only one remains each time → max of the two
        # For two options, deletion of A leaves B and vice versa → worst = max(t1,t2) same as fixed pair
        reselect_worst = fixed_worst
    else:
        reselect_worst = float("inf")
    return {
        "primary_realized_s": t1,
        "secondary_realized_s": t2,
        "fixed_pair_worst_s": fixed_worst,
        "outage_reselect_worst_s": reselect_worst,
        "both_ok": len(times) == 2,
        "any_censored": primary.status == "censored" or (secondary is not None and secondary.status == "censored"),
    }
