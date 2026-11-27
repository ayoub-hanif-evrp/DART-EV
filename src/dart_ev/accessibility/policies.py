"""Accessibility policies B0–B3, DART extension, bounded H."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from dart_ev.accessibility.rcsp import PathResult, energy_constrained_shortest_path, order_statistic_Tk, site_Ls, verify_T2_identity
from dart_ev.network.graph import NetworkGraph


@dataclass
class PolicyChoice:
    policy: str
    site_id: str | None
    path: PathResult
    rank_score: float
    secondary_site_id: str | None = None
    secondary_path: PathResult | None = None
    T_k_s: float = float("inf")
    N_at_deadline: int = 0
    notes: str = ""


def _geo_dist(graph: NetworkGraph, a: str, b: str) -> float:
    ma, mb = graph.edges.get(a), graph.edges.get(b)
    if not ma or not mb or not ma.coords or not mb.coords:
        return float("inf")
    ax, ay = ma.coords[len(ma.coords) // 2]
    bx, by = mb.coords[len(mb.coords) // 2]
    return float(math.hypot(ax - bx, ay - by))


def evaluate_sites(
    graph: NetworkGraph,
    dest_edge: str,
    sites: list[dict],
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    label_cap: int = 500_000,
) -> dict[str, PathResult]:
    return site_Ls(
        graph, dest_edge, sites, time_of=time_of, energy_of=energy_of, budget_kwh=budget_kwh, label_cap=label_cap
    )


def _rank_feasible(results: dict[str, PathResult]) -> list[tuple[str, PathResult]]:
    feas = [(sid, r) for sid, r in results.items() if r.status == "ok" and math.isfinite(r.time_s)]
    feas.sort(key=lambda x: (x[1].time_s, x[1].energy_kwh, x[0]))
    return feas


def policy_B0(graph: NetworkGraph, dest_edge: str, sites: list[dict], **_kw) -> PolicyChoice:
    best = None
    best_d = float("inf")
    for s in sites:
        sid = str(s.get("canonical_id"))
        se = str(s.get("snapped_edge") or "")
        d = _geo_dist(graph, dest_edge, se) if se else float("inf")
        if d < best_d:
            best_d = d
            best = (sid, se)
    if best is None:
        return PolicyChoice("B0", None, PathResult((), float("inf"), float("inf"), "infeasible"), float("inf"))
    return PolicyChoice("B0", best[0], PathResult((), best_d, 0.0, "ok", witness_note="geo_proxy_meters"), best_d, notes="distance_proxy_not_routed")


def policy_B1(
    graph: NetworkGraph,
    dest_edge: str,
    sites: list[dict],
    *,
    energy_of: Callable[[str], float],
    budget_kwh: float,
    k: int = 1,
    deadline_s: float = 900.0,
    label_cap: int = 500_000,
    **_kw,
) -> tuple[PolicyChoice, dict[str, PathResult]]:
    time_ff = lambda e: graph.edges[e].free_flow_time_s
    res = evaluate_sites(graph, dest_edge, sites, time_of=time_ff, energy_of=energy_of, budget_kwh=budget_kwh, label_cap=label_cap)
    ranked = _rank_feasible(res)
    times = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in res.items()}
    Tk = order_statistic_Tk(times, k)
    N = sum(1 for t in times.values() if math.isfinite(t) and t <= deadline_s)
    if not ranked:
        return PolicyChoice("B1", None, PathResult((), float("inf"), float("inf"), "infeasible"), float("inf"), T_k_s=Tk, N_at_deadline=N), res
    sid, path = ranked[0]
    sec = ranked[1] if k >= 2 and len(ranked) > 1 else None
    return (
        PolicyChoice(
            "B1",
            sid,
            path,
            path.time_s,
            secondary_site_id=sec[0] if sec else None,
            secondary_path=sec[1] if sec else None,
            T_k_s=Tk,
            N_at_deadline=N,
            notes=f"T2_identity_ok={verify_T2_identity(times)}",
        ),
        res,
    )


def policy_B2(
    graph: NetworkGraph,
    dest_edge: str,
    sites: list[dict],
    *,
    b1_paths: dict[str, PathResult],
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    k: int = 1,
    deadline_s: float = 900.0,
    **_kw,
) -> PolicyChoice:
    """Causal times on fixed free-flow feasible geometries (B1 paths)."""
    scored: dict[str, PathResult] = {}
    for sid, pr in b1_paths.items():
        if pr.status != "ok":
            scored[sid] = PathResult((), float("inf"), float("inf"), "infeasible")
            continue
        edges = list(pr.edges)
        if not edges and dest_edge:  # same-edge
            scored[sid] = PathResult((), 0.0, 0.0, "ok")
            continue
        tt = sum(time_of(e) for e in edges)
        ee = sum(energy_of(e) for e in edges)
        if ee > budget_kwh + 1e-12:
            scored[sid] = PathResult(tuple(edges), tt, ee, "infeasible")
        else:
            scored[sid] = PathResult(tuple(edges), tt, ee, "ok")
    ranked = _rank_feasible(scored)
    times = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in scored.items()}
    Tk = order_statistic_Tk(times, k)
    N = sum(1 for t in times.values() if math.isfinite(t) and t <= deadline_s)
    if not ranked:
        return PolicyChoice("B2", None, PathResult((), float("inf"), float("inf"), "infeasible"), float("inf"), T_k_s=Tk, N_at_deadline=N)
    sid, path = ranked[0]
    sec = ranked[1] if k >= 2 and len(ranked) > 1 else None
    return PolicyChoice(
        "B2", sid, path, path.time_s,
        secondary_site_id=sec[0] if sec else None,
        secondary_path=sec[1] if sec else None,
        T_k_s=Tk, N_at_deadline=N,
    )


def policy_B3(
    graph: NetworkGraph,
    dest_edge: str,
    sites: list[dict],
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    k: int = 1,
    deadline_s: float = 900.0,
    label_cap: int = 500_000,
    **_kw,
) -> tuple[PolicyChoice, dict[str, PathResult]]:
    res = evaluate_sites(graph, dest_edge, sites, time_of=time_of, energy_of=energy_of, budget_kwh=budget_kwh, label_cap=label_cap)
    ranked = _rank_feasible(res)
    times = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in res.items()}
    Tk = order_statistic_Tk(times, k)
    N = sum(1 for t in times.values() if math.isfinite(t) and t <= deadline_s)
    if not ranked:
        return PolicyChoice("B3", None, PathResult((), float("inf"), float("inf"), "infeasible"), float("inf"), T_k_s=Tk, N_at_deadline=N), res
    sid, path = ranked[0]
    sec = ranked[1] if k >= 2 and len(ranked) > 1 else None
    return (
        PolicyChoice(
            "B3", sid, path, path.time_s,
            secondary_site_id=sec[0] if sec else None,
            secondary_path=sec[1] if sec else None,
            T_k_s=Tk, N_at_deadline=N,
            notes=f"T2_identity_ok={verify_T2_identity(times)}",
        ),
        res,
    )


def policy_DART(
    graph: NetworkGraph,
    dest_edge: str,
    sites: list[dict],
    *,
    snapshot_time_fns: list[Callable[[str], float]],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    b3_paths: dict[str, PathResult],
    k: int = 1,
    deadline_s: float = 900.0,
    **_kw,
) -> PolicyChoice:
    """Rank B3 feasible candidates by upper quartile of up to 3 completed snapshot times."""
    scores: dict[str, float] = {}
    for sid, pr in b3_paths.items():
        if pr.status != "ok":
            continue
        edges = list(pr.edges)
        vals = []
        for tf in snapshot_time_fns[:3]:
            if not edges:
                vals.append(0.0)
            else:
                vals.append(sum(tf(e) for e in edges))
        scores[sid] = float(np.quantile(vals, 0.75)) if vals else float("inf")
    ranked = sorted(scores.items(), key=lambda x: (x[1], x[0]))
    times_b3 = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in b3_paths.items()}
    Tk = order_statistic_Tk(times_b3, k)
    N = sum(1 for t in times_b3.values() if math.isfinite(t) and t <= deadline_s)
    if not ranked:
        return PolicyChoice("DART", None, PathResult((), float("inf"), float("inf"), "infeasible"), float("inf"), T_k_s=Tk, N_at_deadline=N)
    sid = ranked[0][0]
    path = b3_paths[sid]
    sec = None
    if k >= 2 and len(ranked) > 1:
        sid2 = ranked[1][0]
        sec = (sid2, b3_paths[sid2])
    return PolicyChoice(
        "DART", sid, path, ranked[0][1],
        secondary_site_id=sec[0] if sec else None,
        secondary_path=sec[1] if sec else None,
        T_k_s=Tk, N_at_deadline=N,
        notes="upper_quartile_of_completed_snapshots",
    )


def realized_time(path: PathResult, time_of: Callable[[str], float], energy_of: Callable[[str], float], budget_kwh: float) -> PathResult:
    """Stage-03 static field sum (preserved for historical comparison)."""
    if path.status != "ok":
        return PathResult(path.edges, float("inf"), float("inf"), "infeasible")
    edges = list(path.edges)
    tt = sum(time_of(e) for e in edges) if edges else 0.0
    ee = sum(energy_of(e) for e in edges) if edges else 0.0
    if ee > budget_kwh + 1e-12:
        return PathResult(tuple(edges), tt, ee, "energy_violation")
    return PathResult(tuple(edges), tt, ee, "ok")


def fixed_pair_worst_loss(times: list[float]) -> tuple[float, str]:
    """Worst fixed-pair single-site loss = max of the two evaluated option times."""
    finite = [t for t in times if math.isfinite(t)]
    if len(finite) < 2:
        return float("inf"), "insufficient_sites"
    return float(max(finite)), "ok"


def worst_single_site_loss(
    primary: PolicyChoice,
    realized_fn: Callable[[PathResult], PathResult],
) -> tuple[float, str]:
    """Reveal-before-departure reselection: for each deletion take remaining option time; report worst."""
    opts: list[tuple[str, PathResult]] = []
    if primary.site_id and primary.path:
        opts.append((primary.site_id, realized_fn(primary.path)))
    if primary.secondary_site_id and primary.secondary_path:
        opts.append((primary.secondary_site_id, realized_fn(primary.secondary_path)))
    if len(opts) < 2:
        return float("inf"), "insufficient_sites"
    worst = float("-inf")
    for j, (_sid_j, _) in enumerate(opts):
        rest = [opts[i][1] for i in range(len(opts)) if i != j]
        finite = [r.time_s for r in rest if r.status == "ok" and math.isfinite(r.time_s)]
        val = min(finite) if finite else float("inf")
        if val > worst:
            worst = val
    return (worst if math.isfinite(worst) else float("inf")), "ok"
