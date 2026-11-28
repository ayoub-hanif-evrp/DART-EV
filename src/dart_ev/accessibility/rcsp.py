"""Exact frozen-snapshot resource-constrained shortest paths (time + energy).

Exact for nonnegative additive time/energy under a frozen cost field — NOT
exact dynamic time-dependent shortest path with evolving costs along the route.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Callable

import networkx as nx

from dart_ev.network.graph import NetworkGraph


@dataclass(frozen=True)
class Label:
    node: str
    time_s: float
    energy_kwh: float


@dataclass
class PathResult:
    edges: tuple[str, ...]
    time_s: float
    energy_kwh: float
    status: str = "ok"  # ok | infeasible | unresolved | trivial_certified
    n_labels: int = 0
    certified: bool = True
    witness_note: str = ""


def _dominates(a_t: float, a_e: float, b_t: float, b_e: float, tol: float = 1e-12) -> bool:
    """A dominates B if both dimensions <= and at least one strictly <."""
    le = (a_t <= b_t + tol) and (a_e <= b_e + tol)
    strict = (a_t < b_t - tol) or (a_e < b_e - tol)
    return le and strict


def energy_constrained_shortest_path(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    label_cap: int = 500_000,
    tol: float = 1e-12,
) -> PathResult:
    """Label-setting RCSP on edge-nodes of NetworkGraph.

    Nodes of nx_digraph are SUMO edges; traversing node v incurs time/energy of v.
    Origin and dest are edge IDs. Same-edge: zero continuation if origin==dest.
    """
    if origin not in graph.edges or dest not in graph.edges:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    if origin == dest:
        return PathResult((), 0.0, 0.0, status="ok", certified=True, witness_note="same_edge")

    # Trivial certificates
    try:
        t_path = nx.dijkstra_path(graph.nx_digraph, origin, dest, weight=lambda u, v, d: time_of(v))
    except nx.NetworkXNoPath:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    t_time = sum(time_of(e) for e in t_path[1:])  # skip counting origin edge as traversal from itself
    # Path from origin edge-node: first node is origin; cost of leaving origin starts at successors
    # Convention: path list includes origin; cost = sum over edges after origin (the path nodes from index 1)
    t_energy = sum(energy_of(e) for e in t_path[1:])
    if t_energy <= budget_kwh + tol:
        return PathResult(
            tuple(t_path[1:]),
            t_time,
            t_energy,
            status="ok",
            certified=True,
            witness_note="unconstrained_time_feasible",
        )

    try:
        e_path = nx.dijkstra_path(graph.nx_digraph, origin, dest, weight=lambda u, v, d: energy_of(v))
    except nx.NetworkXNoPath:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    e_energy = sum(energy_of(e) for e in e_path[1:])
    if e_energy > budget_kwh + tol:
        return PathResult(
            (),
            float("inf"),
            float("inf"),
            status="infeasible",
            certified=True,
            witness_note="energy_shortest_exceeds_budget",
        )

    # Full RCSP label-setting
    # labels[node] = list of nondominated (time, energy)
    labels: dict[str, list[tuple[float, float]]] = {origin: [(0.0, 0.0)]}
    pred: dict[tuple[str, float, float], tuple[str, float, float] | None] = {
        (origin, 0.0, 0.0): None
    }
    # heap of (time, energy, node)
    heap: list[tuple[float, float, str]] = [(0.0, 0.0, origin)]
    n_labels = 1
    best_dest: tuple[float, float] | None = None

    while heap:
        t, e, u = heapq.heappop(heap)
        # Skip obsolete
        if not any(abs(t - lt) <= tol and abs(e - le) <= tol for lt, le in labels.get(u, [])):
            continue
        if u == dest:
            if best_dest is None or t < best_dest[0] - tol or (
                abs(t - best_dest[0]) <= tol and e < best_dest[1] - tol
            ):
                best_dest = (t, e)
            continue
        for v in graph.nx_digraph.successors(u):
            dt = time_of(v)
            de = energy_of(v)
            if not (math.isfinite(dt) and dt > 0 and math.isfinite(de) and de >= 0):
                continue
            nt, ne = t + dt, e + de
            if ne > budget_kwh + tol:
                continue
            if best_dest is not None and nt >= best_dest[0] - tol:
                # time incumbent prune (energy may still matter for ties only)
                if nt > best_dest[0] + tol:
                    continue
            cur = labels.setdefault(v, [])
            dominated = False
            new_cur = []
            for lt, le in cur:
                if _dominates(lt, le, nt, ne, tol):
                    dominated = True
                    new_cur.append((lt, le))
                elif _dominates(nt, ne, lt, le, tol):
                    continue  # drop dominated old
                else:
                    new_cur.append((lt, le))
            if dominated:
                continue
            # also reject equal duplicates
            if any(abs(lt - nt) <= tol and abs(le - ne) <= tol for lt, le in new_cur):
                continue
            new_cur.append((nt, ne))
            labels[v] = new_cur
            pred[(v, nt, ne)] = (u, t, e)
            heapq.heappush(heap, (nt, ne, v))
            n_labels += 1
            if n_labels > label_cap:
                return PathResult(
                    (),
                    float("inf"),
                    float("inf"),
                    status="unresolved",
                    n_labels=n_labels,
                    certified=False,
                    witness_note="label_cap",
                )

    if best_dest is None:
        return PathResult((), float("inf"), float("inf"), status="infeasible", n_labels=n_labels, certified=True)

    # Reconstruct
    bt, be = best_dest
    key = (dest, bt, be)
    # find exact key in pred (float matching)
    matched = None
    for k in pred:
        if k[0] == dest and abs(k[1] - bt) <= tol and abs(k[2] - be) <= tol:
            matched = k
            break
    if matched is None:
        return PathResult(
            (),
            bt,
            be,
            status="unresolved",
            n_labels=n_labels,
            certified=False,
            witness_note="no_pred_chain",
        )
    chain = []
    cur = matched
    while cur is not None:
        chain.append(cur[0])
        cur = pred.get(cur)
    chain.reverse()
    # chain includes origin; continuation edges = chain[1:]
    return PathResult(tuple(chain[1:]), bt, be, status="ok", n_labels=n_labels, certified=True)


def enumerate_best_path(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    max_paths: int = 5000,
) -> PathResult:
    """Exact enumeration on tiny graphs (simple paths)."""
    if origin == dest:
        return PathResult((), 0.0, 0.0, status="ok", certified=True)
    best: PathResult | None = None
    try:
        paths = nx.all_simple_paths(graph.nx_digraph, origin, dest)
    except (nx.NetworkXError, nx.NodeNotFound):
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    n = 0
    capped = False
    for p in paths:
        n += 1
        if n > max_paths:
            capped = True
            break
        edges = tuple(p[1:])
        tt = sum(time_of(e) for e in edges)
        ee = sum(energy_of(e) for e in edges)
        if ee > budget_kwh + 1e-12:
            continue
        if best is None or tt < best.time_s - 1e-12 or (
            abs(tt - best.time_s) <= 1e-12 and (ee < best.energy_kwh - 1e-12 or edges < best.edges)
        ):
            best = PathResult(edges, tt, ee, status="ok", certified=True)
    if capped:
        # Truncated enumeration cannot certify optimality
        if best is None:
            return PathResult(
                (), float("inf"), float("inf"), status="unresolved", certified=False, witness_note="enum_path_cap"
            )
        return PathResult(
            best.edges,
            best.time_s,
            best.energy_kwh,
            status="unresolved",
            certified=False,
            witness_note="enum_path_cap_best_so_far",
        )
    if best is None:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    return best


def _sum_path_costs(
    graph: NetworkGraph,
    path_nodes: list[str],
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
) -> tuple[float, float]:
    edges = path_nodes[1:] if len(path_nodes) > 1 else ()
    tt = sum(time_of(e) for e in edges)
    ee = sum(energy_of(e) for e in edges)
    return tt, ee


def unconstrained_fastest_path(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    tol: float = 1e-12,
) -> PathResult:
    """Min-time path; among time ties pick minimum energy (Prompt 05 §4.4)."""
    if origin not in graph.edges or dest not in graph.edges:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    if origin == dest:
        return PathResult((), 0.0, 0.0, status="ok", certified=True, witness_note="same_edge")
    try:
        max_t = max((time_of(e) for e in graph.edges), default=1.0)
        max_e = max((energy_of(e) for e in graph.edges), default=1.0)
        tie_scale = max(max_t * len(graph.edges), 1.0) * 1e-12 * max(max_e, 1e-9)

        def lex_weight(_u, _v, _d):
            return time_of(_v) + energy_of(_v) * tie_scale

        path = nx.dijkstra_path(graph.nx_digraph, origin, dest, weight=lex_weight)
    except nx.NetworkXNoPath:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    tt, ee = _sum_path_costs(graph, path, time_of, energy_of)
    return PathResult(tuple(path[1:]), tt, ee, status="ok", certified=True, witness_note="time_then_energy_lex")


def minimum_energy_path(
    graph: NetworkGraph,
    origin: str,
    dest: str,
    *,
    energy_of: Callable[[str], float],
    time_of: Callable[[str], float] | None = None,
    tol: float = 1e-12,
) -> PathResult:
    """Unconstrained minimum-energy path."""
    _time = time_of or (lambda e: graph.edges[e].free_flow_time_s)
    if origin not in graph.edges or dest not in graph.edges:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    if origin == dest:
        return PathResult((), 0.0, 0.0, status="ok", certified=True, witness_note="same_edge")
    try:
        e_path = nx.dijkstra_path(graph.nx_digraph, origin, dest, weight=lambda _u, _v, d: energy_of(_v))
    except nx.NetworkXNoPath:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    tt, ee = _sum_path_costs(graph, e_path, _time, energy_of)
    if not math.isfinite(ee) or ee < 0:
        return PathResult((), float("inf"), float("inf"), status="infeasible", certified=True)
    return PathResult(tuple(e_path[1:]), tt, ee, status="ok", certified=True)


def site_Ls(
    graph: NetworkGraph,
    dest_edge: str,
    sites: list[dict],
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    label_cap: int = 500_000,
) -> dict[str, PathResult]:
    out: dict[str, PathResult] = {}
    for site in sites:
        sid = str(site.get("canonical_id") or site.get("site_id"))
        se = str(site.get("snapped_edge") or site.get("edge_id") or "")
        if not se or se not in graph.edges:
            out[sid] = PathResult((), float("inf"), float("inf"), status="infeasible")
            continue
        out[sid] = energy_constrained_shortest_path(
            graph, dest_edge, se, time_of=time_of, energy_of=energy_of, budget_kwh=budget_kwh, label_cap=label_cap
        )
    return out


def order_statistic_Tk(site_times: dict[str, float], k: int) -> float:
    finite = sorted(t for t in site_times.values() if math.isfinite(t))
    if len(finite) < k:
        return float("inf")
    return float(finite[k - 1])


def verify_T2_identity(site_times: dict[str, float]) -> bool:
    """T2 == max_j min_{s != j} L_s for |S|>=2 with inf semantics."""
    ids = list(site_times.keys())
    if len(ids) < 2:
        return order_statistic_Tk(site_times, 2) == float("inf")
    t2 = order_statistic_Tk(site_times, 2)
    worst = []
    for j in ids:
        rest = [site_times[s] for s in ids if s != j]
        finite = [x for x in rest if math.isfinite(x)]
        worst.append(min(finite) if finite else float("inf"))
    alt = max(worst) if worst else float("inf")
    if math.isinf(t2) and math.isinf(alt):
        return True
    return abs(t2 - alt) <= 1e-9
