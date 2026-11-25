"""Predicted journey feasibility for policy F/H selection (causal vs retrospective)."""
from __future__ import annotations

from dataclasses import dataclass

from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import NetworkGraph
from dart_ev.routing.replay import replay_journey
from dart_ev.traffic.costs import EdgeCostModel


@dataclass(frozen=True)
class PredictedJourney:
    feasible: bool
    predicted_travel_time_s: float
    Qk_soc_fraction: float
    prefix_ok: bool
    reason: str


def evaluate_predicted_journey(
    graph: NetworkGraph,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    route_edges: list[str],
    depart_t: float,
    *,
    sites: list[dict],
    k: int,
    b_fraction: float,
    usable_capacity_kwh: float,
    mode: str = "causal",
    depart_soc_fraction: float = 1.0,
) -> PredictedJourney:
    """Feasible if prefix OK at depart_soc and finite k-site reserve witness."""
    rep = replay_journey(
        graph,
        cost_model,
        energy_params,
        route_edges,
        depart_t,
        sites=sites,
        k=k,
        b_fraction=b_fraction,
        usable_capacity_kwh=usable_capacity_kwh,
        mode=mode,
    )
    if not rep.legal or rep.traversal_status != "ok":
        return PredictedJourney(
            False,
            0.0,
            float("inf"),
            False,
            rep.traversal_status,
        )
    tt = rep.arrival_t - depart_t
    # Required departure SOC must be met from declared start SOC for admissibility.
    soc_ok = depart_soc_fraction >= rep.Qk_soc_fraction and rep.prefix_ok
    ak_ok = rep.Ak_kwh < float("inf")
    feasible = bool(soc_ok and ak_ok and rep.prefix_ok)
    reason = "ok" if feasible else "infeasible_predicted"
    if not ak_ok:
        reason = "insufficient_distinct_sites"
    elif not rep.prefix_ok:
        reason = "prefix_infeasible"
    elif not soc_ok:
        reason = "soc_below_Qk"
    return PredictedJourney(
        feasible,
        tt,
        rep.Qk_soc_fraction,
        rep.prefix_ok,
        reason,
    )