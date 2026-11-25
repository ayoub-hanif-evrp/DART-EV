"""A_k, R_k, Q_k order statistics over distinct charging sites."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from dart_ev.energy.model import EnergyParams, path_energy_kwh
from dart_ev.network.graph import NetworkGraph
from dart_ev.routing.paths import shortest_by_weight, score_path
from dart_ev.traffic.costs import EdgeCostModel


@dataclass
class SiteRecord:
    site_id: str
    dest_edge: str
    continuation_edges: tuple[str, ...]
    continuation_energy_kwh: float
    status: str


def kth_site_energy(requirements: list[float], k: int) -> float:
    """k-th smallest over distinct sites; inf if fewer than k finite values."""
    finite = sorted(x for x in requirements if math.isfinite(x))
    if len(finite) < k:
        return float("inf")
    return finite[k - 1]


def compute_Ak(
    site_energies_kwh: list[float],
    k: int,
) -> float:
    return kth_site_energy(site_energies_kwh, k)


def compute_Rk(Ak_kwh: float, b_fraction: float, usable_capacity_kwh: float) -> float:
    b_kwh = b_fraction * usable_capacity_kwh
    if not math.isfinite(Ak_kwh):
        return float("inf")
    return b_kwh + Ak_kwh


def compute_Qk(
    route_energy_kwh: float,
    Rk_kwh: float,
    usable_capacity_kwh: float,
) -> float:
    """Required departure SOC fraction (nonnegative pilot)."""
    if usable_capacity_kwh <= 0:
        return float("inf")
    return (route_energy_kwh + Rk_kwh) / usable_capacity_kwh


def continuation_energy_to_site(
    graph: NetworkGraph,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    dest_edge: str,
    site_edge: str,
    arrival_t: float,
    *,
    search_cap: int = 3,
) -> tuple[tuple[str, ...] | None, float, str]:
    if dest_edge == site_edge:
        return (), 0.0, "ok"
    def w_energy(_u, v, _d):
        meta = graph.edges[v]
        tt, _ = cost_model._causal_tt(v, arrival_t)
        return energy_params.edge_energy_kwh(meta.length_m, tt)

    path = shortest_by_weight(graph, dest_edge, site_edge, w_energy)
    if not path:
        return None, float("inf"), "no_path"
    trav, e = score_path(list(path), arrival_t, cost_model, energy_params, mode="causal")
    if trav.status != "ok":
        return tuple(path), float("inf"), trav.status
    return tuple(path), e, "ok"


# Cache continuations by destination / site / coarse arrival bin (60 s).
_CONTINUATION_CACHE: dict[tuple[str, str, int], SiteRecord] = {}


def site_requirements_for_destination(
    graph: NetworkGraph,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    dest_edge: str,
    arrival_t: float,
    sites: list[dict[str, Any]],
    search_cap: int = 3,
) -> list[SiteRecord]:
    out: list[SiteRecord] = []
    seen_sites: set[str] = set()
    arrival_bin = int(arrival_t // 60) * 60
    for site in sites:
        sid = str(site.get("canonical_id") or site.get("site_id") or site.get("source_id"))
        if sid in seen_sites:
            continue
        seen_sites.add(sid)
        site_edge = site.get("snapped_edge") or site.get("edge_id")
        if not site_edge or str(site_edge) not in graph.edges:
            out.append(
                SiteRecord(sid, dest_edge, (), float("inf"), "site_not_snapped")
            )
            continue
        site_edge_s = str(site_edge)
        key = (dest_edge, site_edge_s, arrival_bin)
        if key in _CONTINUATION_CACHE:
            out.append(_CONTINUATION_CACHE[key])
            continue
        path, e, status = continuation_energy_to_site(
            graph, cost_model, energy_params, dest_edge, site_edge_s, float(arrival_bin), search_cap=search_cap
        )
        rec = SiteRecord(sid, dest_edge, path or (), e, status)
        _CONTINUATION_CACHE[key] = rec
        out.append(rec)
    return out


def clear_continuation_cache() -> None:
    _CONTINUATION_CACHE.clear()