"""A_k, R_k, Q_k order statistics over distinct charging sites."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import NetworkGraph
from dart_ev.routing.paths import shortest_by_weight, score_path
from dart_ev.traffic.costs import EdgeCostModel, ForecastSnapshot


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


def compute_Ak(site_energies_kwh: list[float], k: int) -> float:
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
    mode: str = "causal",
    snapshot: ForecastSnapshot | None = None,
) -> tuple[tuple[str, ...] | None, float, str]:
    """Energy of continuation from destination to site.

    Dijkstra path includes dest_edge as origin node. Scoring skips re-charging the
    destination edge (vehicle already arrived at dest) — path[1:] is scored.
    """
    if dest_edge == site_edge:
        return (), 0.0, "ok"

    as_of = snapshot.as_of if snapshot is not None else arrival_t

    def w_energy(_u, v, _d):
        meta = graph.edges[v]
        if mode in {"causal", "snapshot"}:
            snap = snapshot or cost_model.build_snapshot(as_of)
            tt, _, _ = snap.travel_time(v, meta.free_flow_time_s)
        elif mode == "free_flow":
            tt = meta.free_flow_time_s
        else:
            tt, _ = cost_model._retrospective_tt(v, arrival_t)
        return energy_params.edge_energy_kwh(meta.length_m, tt)

    path = shortest_by_weight(graph, dest_edge, site_edge, w_energy)
    if not path:
        return None, float("inf"), "no_path"
    # Skip destination edge already traversed by the main journey.
    score_edges = list(path[1:]) if path and path[0] == dest_edge else list(path)
    if not score_edges:
        return (), 0.0, "ok"
    trav, e = score_path(
        score_edges,
        arrival_t,
        cost_model,
        energy_params,
        mode=mode if mode != "snapshot" else "causal",
        snapshot=snapshot,
    )
    if trav.status != "ok":
        return tuple(score_edges), float("inf"), trav.status
    return tuple(score_edges), e, "ok"


class ContinuationCache:
    """Instance-scoped cache; keys include site_id, mode, energy, graph identity."""

    def __init__(self) -> None:
        self._store: dict[tuple, SiteRecord] = {}

    def clear(self) -> None:
        self._store.clear()

    def get(self, key: tuple) -> SiteRecord | None:
        return self._store.get(key)

    def put(self, key: tuple, rec: SiteRecord) -> None:
        self._store[key] = rec


# Module-level default for back-compat; prefer passing an instance.
_CONTINUATION_CACHE = ContinuationCache()


def clear_continuation_cache() -> None:
    _CONTINUATION_CACHE.clear()


def site_requirements_for_destination(
    graph: NetworkGraph,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    dest_edge: str,
    arrival_t: float,
    sites: list[dict[str, Any]],
    search_cap: int = 3,
    *,
    mode: str = "causal",
    snapshot: ForecastSnapshot | None = None,
    cache: ContinuationCache | None = None,
    inventory_version: str = "default",
) -> list[SiteRecord]:
    out: list[SiteRecord] = []
    seen_sites: set[str] = set()
    cache = cache or _CONTINUATION_CACHE
    as_of = snapshot.as_of if snapshot is not None else arrival_t
    arrival_bin = int(arrival_t // 60) * 60
    energy_key = (round(energy_params.alpha_kwh_per_km, 6), round(energy_params.p_aux_kw, 6))
    graph_key = str(getattr(graph, "net_path", id(graph)))

    for site in sites:
        sid = str(site.get("canonical_id") or site.get("site_id") or site.get("source_id"))
        if sid in seen_sites:
            continue
        seen_sites.add(sid)
        site_edge = site.get("snapped_edge") or site.get("edge_id")
        if not site_edge or str(site_edge) not in graph.edges:
            out.append(SiteRecord(sid, dest_edge, (), float("inf"), "site_not_snapped"))
            continue
        site_edge_s = str(site_edge)
        key = (
            dest_edge,
            site_edge_s,
            sid,
            arrival_bin,
            mode,
            energy_key,
            inventory_version,
            graph_key,
            round(float(as_of), 1),
        )
        cached = cache.get(key)
        if cached is not None:
            # Guard: never return a record for a different physical site.
            if cached.site_id != sid:
                raise RuntimeError(f"cache collision: expected {sid}, got {cached.site_id}")
            out.append(cached)
            continue
        path, e, status = continuation_energy_to_site(
            graph,
            cost_model,
            energy_params,
            dest_edge,
            site_edge_s,
            float(arrival_t),
            search_cap=search_cap,
            mode=mode,
            snapshot=snapshot,
        )
        rec = SiteRecord(sid, dest_edge, path or (), e, status)
        cache.put(key, rec)
        out.append(rec)
    return out
