"""Independent verifier for Stage 3 witnesses (not the policy scoring stack)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable

from dart_ev.network.graph import NetworkGraph
from dart_ev.util.hashing import hash_edge_sequence


@dataclass
class VerifyResult:
    ok: bool
    reasons: list[str]
    recomputed_time_s: float
    recomputed_energy_kwh: float
    path_hash: str


def independent_traverse(
    graph: NetworkGraph,
    edges: list[str],
    *,
    origin_edge: str,
    dest_site_edge: str,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    expected_path_id: str | None = None,
) -> VerifyResult:
    """Recompute time/energy from frozen edge list with connectivity checks.

    Does not call routing.replay_journey. Origin edge is the continuation start;
    `edges` are the continuation edges after origin (may be empty if same-edge).
    """
    reasons: list[str] = []
    if origin_edge not in graph.edges:
        return VerifyResult(False, ["unknown_origin"], float("inf"), float("inf"), "")
    if dest_site_edge not in graph.edges:
        return VerifyResult(False, ["unknown_site_edge"], float("inf"), float("inf"), "")

    if not edges:
        if origin_edge != dest_site_edge:
            reasons.append("empty_path_but_different_endpoints")
            return VerifyResult(False, reasons, float("inf"), float("inf"), "")
        h = hash_edge_sequence([])
        allowed = {h, hash_edge_sequence([origin_edge])}
        if expected_path_id is not None and expected_path_id not in allowed:
            reasons.append("path_hash_mismatch_empty")
            return VerifyResult(False, reasons, 0.0, 0.0, h)
        return VerifyResult(True, [], 0.0, 0.0, h)

    # Connectivity: first edge must be successor of origin
    if not graph.nx_digraph.has_edge(origin_edge, edges[0]):
        reasons.append("illegal_first_hop")
    for i in range(1, len(edges)):
        if not graph.nx_digraph.has_edge(edges[i - 1], edges[i]):
            reasons.append(f"illegal_turn:{edges[i-1]}->{edges[i]}")
    if edges[-1] != dest_site_edge:
        reasons.append("path_does_not_end_at_site")

    tt = 0.0
    ee = 0.0
    for e in edges:
        if e not in graph.edges:
            reasons.append(f"unknown_edge:{e}")
            continue
        te = time_of(e)
        en = energy_of(e)
        if not (math.isfinite(te) and te > 0):
            reasons.append(f"bad_time:{e}")
        if not (math.isfinite(en) and en >= 0):
            reasons.append(f"bad_energy:{e}")
        tt += te
        ee += en
    if ee > budget_kwh + 1e-9:
        reasons.append("budget_exceeded")
    h = hash_edge_sequence(edges)
    if expected_path_id is not None and expected_path_id != h:
        reasons.append("path_hash_mismatch")
    return VerifyResult(len(reasons) == 0, reasons, tt, ee, h)
