"""Independent replay validator (separate from policy scoring)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from dart_ev.energy.model import EnergyParams, prefix_feasibility_nonnegative, prefix_feasibility_signed
from dart_ev.network.graph import NetworkGraph
from dart_ev.routing.reserve import (
    ContinuationCache,
    compute_Ak,
    compute_Qk,
    compute_Rk,
    site_requirements_for_destination,
)
from dart_ev.traffic.costs import EdgeCostModel, ForecastSnapshot


@dataclass
class ReplayResult:
    legal: bool
    traversal_status: str
    route_energy_kwh: float
    arrival_t: float
    Ak_kwh: float
    Rk_kwh: float
    Qk_soc_fraction: float
    prefix_ok: bool
    reasons: list[str]
    site_records: list[dict[str, Any]]
    predicted_travel_time_s: float = 0.0
    imputed_fraction: float = 0.0


def replay_journey(
    graph: NetworkGraph,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    route_edges: list[str],
    depart_t: float,
    *,
    sites: list[dict[str, Any]],
    k: int,
    b_fraction: float,
    usable_capacity_kwh: float,
    mode: str = "causal",
    signed_trace: list[float] | None = None,
    dwell_s: float = 0.0,
    snapshot: ForecastSnapshot | None = None,
    cache: ContinuationCache | None = None,
    inventory_version: str = "default",
    evaluation_mode: str | None = None,
) -> ReplayResult:
    """Replay a journey.

    `mode` is the information mode for route traversal AND continuation
    (unless evaluation_mode overrides evaluation only — reserved for future).
    For fair S/T/E/F/H comparisons, call once with predicted mode and once with
    realized evaluation on the same route witnesses.
    """
    reasons: list[str] = []
    if not graph.is_legal_path(route_edges):
        return ReplayResult(
            False,
            "illegal_path",
            0.0,
            depart_t,
            float("inf"),
            float("inf"),
            float("inf"),
            False,
            ["illegal_edges"],
            [],
        )

    eval_mode = evaluation_mode or mode
    snap = snapshot
    if eval_mode in {"causal", "snapshot"} and snap is None:
        snap = cost_model.build_snapshot(depart_t)

    trav = cost_model.traverse(route_edges, depart_t, mode=eval_mode, snapshot=snap)
    if trav.status != "ok":
        return ReplayResult(
            False,
            trav.status,
            0.0,
            depart_t,
            float("inf"),
            float("inf"),
            float("inf"),
            False,
            [trav.status],
            [],
        )

    arrival_t = depart_t + trav.total_time_s + dwell_s
    route_e = sum(
        energy_params.edge_energy_kwh(leg.distance_m, leg.travel_time_s) for leg in trav.legs
    )

    cont_mode = eval_mode
    site_recs = site_requirements_for_destination(
        graph,
        cost_model,
        energy_params,
        route_edges[-1],
        arrival_t,
        sites,
        mode=cont_mode,
        snapshot=snap if cont_mode in {"causal", "snapshot"} else None,
        cache=cache,
        inventory_version=inventory_version,
    )
    energies = [r.continuation_energy_kwh for r in site_recs]
    Ak = compute_Ak(energies, k)
    Rk = compute_Rk(Ak, b_fraction, usable_capacity_kwh)
    Qk = compute_Qk(route_e, Rk, usable_capacity_kwh)

    if signed_trace is not None:
        prefix = prefix_feasibility_signed(
            signed_trace,
            usable_capacity_kwh,
            depart_soc_fraction=1.0,
            reserve_kwh=Rk,
        )
    else:
        prefix = prefix_feasibility_nonnegative(
            trav, energy_params, usable_capacity_kwh, reserve_kwh=Rk
        )

    if trav.imputed_fraction > 0.5:
        reasons.append("high_imputation")

    return ReplayResult(
        legal=True,
        traversal_status=trav.status,
        route_energy_kwh=route_e,
        arrival_t=arrival_t,
        Ak_kwh=Ak,
        Rk_kwh=Rk,
        Qk_soc_fraction=Qk,
        prefix_ok=prefix.feasible,
        reasons=reasons,
        site_records=[r.__dict__ for r in site_recs],
        predicted_travel_time_s=trav.total_time_s,
        imputed_fraction=trav.imputed_fraction,
    )
