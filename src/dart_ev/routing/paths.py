"""Candidate path pool generation for pilot policies."""
from __future__ import annotations

import heapq
import logging
from dataclasses import dataclass
from typing import Callable

import networkx as nx

from dart_ev.energy.model import EnergyParams, path_energy_kwh
from dart_ev.network.graph import NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel, PathTraversal
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CandidatePath:
    edges: tuple[str, ...]
    path_id: str
    generator: str


def _dedupe(paths: list[CandidatePath], cap: int) -> list[CandidatePath]:
    seen: set[tuple[str, ...]] = set()
    out: list[CandidatePath] = []
    for p in paths:
        if p.edges in seen:
            continue
        seen.add(p.edges)
        out.append(p)
        if len(out) >= cap:
            break
    return out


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
) -> list[CandidatePath]:
    w_sum = w_time + w_energy
    wt, we = w_time / w_sum, w_energy / w_sum

    def w_dist(_u, v, _d):
        return graph.edges[v].length_m

    def w_fft(_u, v, _d):
        return graph.edges[v].free_flow_time_s

    def w_causal(_u, v, _d):
        tt, _ = cost_model._causal_tt(v, depart_t)
        return tt

    # Named policy witnesses are retained even if edge sequences coincide
    # (same geometry may be free-flow and causal-fastest under sparse bins).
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

    # Energy-shortest under causal snapshot travel times
    def w_energy(_u, v, _d):
        meta = graph.edges[v]
        tt, _ = cost_model._causal_tt(v, depart_t)
        return energy_params.edge_energy_kwh(meta.length_m, tt if tt == tt else meta.free_flow_time_s)

    p_e = shortest_by_weight(graph, origin, dest, w_energy)
    if p_e:
        named.append(CandidatePath(tuple(p_e), hash_edge_sequence(p_e), "causal_min_energy"))

    def w_combo(_u, v, _d):
        meta = graph.edges[v]
        tt, _ = cost_model._causal_tt(v, depart_t)
        e = energy_params.edge_energy_kwh(meta.length_m, tt)
        return wt * tt + we * e

    p_c = shortest_by_weight(graph, origin, dest, w_combo)
    if p_c:
        named.append(CandidatePath(tuple(p_c), hash_edge_sequence(p_c), "weighted_time_energy"))

    extras: list[CandidatePath] = []
    for i, p in enumerate(k_shortest_paths(graph, origin, dest, 3, w_causal)):
        extras.append(CandidatePath(tuple(p), hash_edge_sequence(p), f"k_shortest_causal_{i}"))

    # Prefer unique edge sequences; keep all named generators as aliases when identical.
    out: list[CandidatePath] = []
    seen_edges: set[tuple[str, ...]] = set()
    seen_names: set[str] = set()
    for p in named + extras:
        if p.generator in seen_names:
            continue
        if p.edges in seen_edges and p.generator.startswith("k_shortest"):
            continue
        out.append(p)
        seen_names.add(p.generator)
        seen_edges.add(p.edges)
        if len(out) >= cap:
            break
    return out


def score_path(
    edges: list[str],
    depart_t: float,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    mode: str = "causal",
) -> tuple[PathTraversal, float]:
    trav = cost_model.traverse(edges, depart_t, mode=mode)
    e = path_energy_kwh(trav, energy_params)
    return trav, e