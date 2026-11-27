"""Shared physical endpoint convention for Stage 5 microscopic probes."""
from __future__ import annotations

import math
from typing import Any, Callable

from dart_ev.network.graph import NetworkGraph

# SUMO departs at the start of the first route edge at position 0.
DEFAULT_DEPART_POS_M = 0.0
# Arrival proxy: end of the site (charging-snap) edge unless partial coords are frozen.
DEFAULT_ARRIVAL_POS = "end"


def sumo_route_edges(origin_edge: str, continuation_edges: list[str] | str) -> list[str]:
    """Build SUMO route including the shared origin edge at departPos=0."""
    if isinstance(continuation_edges, str):
        cont = [e for e in continuation_edges.split() if e]
    else:
        cont = list(continuation_edges)
    if not cont:
        return [origin_edge] if origin_edge else []
    if cont[0] == origin_edge:
        return cont
    return [origin_edge] + cont


def origin_equals_site(origin_edge: str, site_edge: str) -> bool:
    return str(origin_edge) == str(site_edge)


def initial_edge_travel_s(
    graph: NetworkGraph,
    origin_edge: str,
    time_of: Callable[[str], float] | None = None,
    *,
    depart_pos_m: float = DEFAULT_DEPART_POS_M,
) -> float:
    """Traverse remainder of origin edge from depart_pos to downstream end."""
    if origin_edge not in graph.edges:
        return float("nan")
    meta = graph.edges[origin_edge]
    if depart_pos_m <= 0:
        if time_of is not None:
            return float(time_of(origin_edge))
        return float(meta.free_flow_time_s)
    if depart_pos_m >= meta.length_m - 1e-6:
        return 0.0
    frac = max(0.0, (meta.length_m - depart_pos_m) / meta.length_m)
    base = float(time_of(origin_edge)) if time_of is not None else float(meta.free_flow_time_s)
    return base * frac


def adjust_model_estimate_s(
    estimate_s: float,
    graph: NetworkGraph,
    origin_edge: str,
    time_of: Callable[[str], float] | None = None,
    *,
    depart_pos_m: float = DEFAULT_DEPART_POS_M,
    site_edge: str | None = None,
) -> float:
    """Add initial-edge cost consistently; origin==site uses same position convention."""
    if not math.isfinite(estimate_s):
        return estimate_s
    if site_edge is not None and origin_equals_site(origin_edge, site_edge):
        # Same-edge continuation: full-edge proxy already counted in witness or zero-hop.
        return estimate_s
    inc = initial_edge_travel_s(graph, origin_edge, time_of, depart_pos_m=depart_pos_m)
    if not math.isfinite(inc):
        return float("nan")
    return estimate_s + inc


def site_arrival_spec(site_edge: str, *, pos: str | float = DEFAULT_ARRIVAL_POS) -> dict[str, Any]:
    return {
        "arrival_edge": str(site_edge),
        "arrival_pos_m": pos,
        "endpoint_note": "end_of_site_edge_proxy_not_charger_door",
    }


def endpoint_record(
    *,
    origin_edge: str,
    site_edge: str,
    continuation_edges: list[str] | str,
    depart_pos_m: float = DEFAULT_DEPART_POS_M,
) -> dict[str, Any]:
    route = sumo_route_edges(origin_edge, continuation_edges)
    arr = site_arrival_spec(site_edge)
    return {
        "origin_edge": origin_edge,
        "origin_pos_m": depart_pos_m,
        "departPos": depart_pos_m,
        "site_edge": site_edge,
        "sumo_route_edges": route,
        "route_length_edges": len(route),
        "origin_eq_site": origin_equals_site(origin_edge, site_edge),
        **arr,
    }