"""Candidate path pool generation for pilot policies."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

import networkx as nx

from dart_ev.energy.model import EnergyParams, path_energy_kwh
from dart_ev.network.graph import NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel, ForecastSnapshot, PathTraversal
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CandidatePath:
    edges: tuple[str, ...]
    path_id: str
    generator: str


def shortest_by_weight(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    weight: Callable[[str, str, dict], float],
) -> list[str] | None:
    try:
        return nx.dijkstra_path(graph.nx_digraph, origin, dest, weight=weight)
    except nx.NetworkXNoPath:
        return None


def k_shortest_paths(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    k: int,
    weight: Callable[[str, str, dict], float],
) -> list[list[str]]:
    paths: list[list[str]] = []
    try:
        gen = nx.shortest_simple_paths(graph.nx_digraph, origin, dest, weight=weight)
        for path in gen:
            paths.append(path)
            if len(paths) >= k:
                break
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []
    return paths


def build_candidate_pool(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    depart_t: float,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    *,
    cap: int = 6,
    w_time: float = 0.7,
    w_energy: float = 0.3,
    time_scale_s: float = 3600.0,
    energy_scale_kwh: float = 1.0,
    snapshot: ForecastSnapshot | None = None,
) -> list[CandidatePath]:
    """Build candidate pool.

    Named generators are retained as aliases even when geometries coincide.
    Cap counts unique edge sequences; aliases do not consume extra unique slots
    beyond the named set, but total returned list may include aliases up to a
    soft bound of cap + n_named.
    """
    w_sum = w_time + w_energy
    wt, we = w_time / w_sum, w_energy / w_sum
    snap = snapshot or cost_model.build_snapshot(depart_t)

    def w_dist(_u, v, _d):
        return graph.edges[v].length_m

    def w_fft(_u, v, _d):
        return graph.edges[v].free_flow_time_s

    def w_causal(_u, v, _d):
        tt, _, _ = snap.travel_time(v, graph.edges[v].free_flow_time_s)
        return tt

    named: list[CandidatePath] = []
    defs = [
        ("static_shortest", w_dist),
        ("free_flow_fastest", w_fft),
        ("causal_fastest", w_causal),
    ]
    for name, wf in defs:
        p = shortest_by_weight(graph, origin, dest, wf)
        if p:
            named.append(CandidatePath(tuple(p), hash_edge_sequence(p), name))

    def w_energy(_u, v, _d):
        meta = graph.edges[v]
        tt, _, _ = snap.travel_time(v, meta.free_flow_time_s)
        return energy_params.edge_energy_kwh(meta.length_m, tt if math_isfinite(tt) else meta.free_flow_time_s)

    p_e = shortest_by_weight(graph, origin, dest, w_energy)
    if p_e:
        named.append(CandidatePath(tuple(p_e), hash_edge_sequence(p_e), "causal_min_energy"))

    def w_combo(_u, v, _d):
        meta = graph.edges[v]
        tt, _, _ = snap.travel_time(v, meta.free_flow_time_s)
        if not math_isfinite(tt):
            tt = meta.free_flow_time_s
        e = energy_params.edge_energy_kwh(meta.length_m, tt)
        # Normalize to comparable dimensionless units before blending.
        return wt * (tt / time_scale_s) + we * (e / energy_scale_kwh)

    p_c = shortest_by_weight(graph, origin, dest, w_combo)
    if p_c:
        named.append(CandidatePath(tuple(p_c), hash_edge_sequence(p_c), "weighted_time_energy"))

    extras: list[CandidatePath] = []
    for i, p in enumerate(k_shortest_paths(graph, origin, dest, 3, w_causal)):
        extras.append(CandidatePath(tuple(p), hash_edge_sequence(p), f"k_shortest_causal_{i}"))

    # Unique geometries fill the cap; named aliases preserved separately.
    unique: list[CandidatePath] = []
    seen_edges: set[tuple[str, ...]] = set()
    aliases: list[CandidatePath] = []
    for p in named + extras:
        if p.edges not in seen_edges:
            if len(seen_edges) >= cap and p.generator.startswith("k_shortest"):
                continue
            if len(seen_edges) >= cap and p not in named:
                continue
            seen_edges.add(p.edges)
            unique.append(p)
        else:
            # Preserve named alias generators for policy selection by name.
            if not p.generator.startswith("k_shortest"):
                aliases.append(p)

    # Ensure every named generator appears (alias ok)
    out: list[CandidatePath] = []
    seen_names: set[str] = set()
    for p in unique + aliases + named:
        if p.generator in seen_names:
            continue
        out.append(p)
        seen_names.add(p.generator)
    return out


def math_isfinite(x: float) -> bool:
    import math

    return math.isfinite(x)


def score_path(
    edges: list[str],
    depart_t: float,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    mode: str = "causal",
    snapshot: ForecastSnapshot | None = None,
) -> tuple[PathTraversal, float]:
    trav = cost_model.traverse(edges, depart_t, mode=mode, snapshot=snapshot)
    e = path_energy_kwh(trav, energy_params)
    return trav, e


def unique_path_count(pool: list[CandidatePath]) -> int:
    return len({p.edges for p in pool})
