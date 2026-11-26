"""RCSP vs enumeration battery and adversarial fixtures."""
from __future__ import annotations

import json
import random
from pathlib import Path

import networkx as nx

from dart_ev.accessibility.rcsp import enumerate_best_path, energy_constrained_shortest_path, verify_T2_identity
from dart_ev.network.graph import EdgeMeta, NetworkGraph
from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json


def _random_tiny(seed: int, n_nodes: int = 6, p: float = 0.4) -> NetworkGraph:
    rng = random.Random(seed)
    g = nx.gnp_random_graph(n_nodes, p, seed=seed, directed=True)
    # ensure weakly connected-ish by adding a path
    nodes = list(range(n_nodes))
    for i in range(n_nodes - 1):
        g.add_edge(nodes[i], nodes[i + 1])
    edges: dict[str, EdgeMeta] = {}
    nxg = nx.DiGraph()
    # map nodes to edge-ids: use node names as edge ids for tiny tests
    for u, v in g.edges():
        eid = f"e{u}_{v}"
        length = rng.uniform(50, 500)
        speed = rng.uniform(5, 20)
        edges[eid] = EdgeMeta(eid, length, speed, length / speed, str(u), str(v), [(0, 0), (length, 0)])
        nxg.add_node(eid)
    # connect edge-nodes when head-tail match
    by_from: dict[str, list[str]] = {}
    by_to: dict[str, list[str]] = {}
    for eid, meta in edges.items():
        by_from.setdefault(meta.from_node, []).append(eid)
        by_to.setdefault(meta.to_node, []).append(eid)
    for eid, meta in edges.items():
        for nxt in by_from.get(meta.to_node, []):
            if nxt != eid:
                nxg.add_edge(eid, nxt)
    return NetworkGraph(Path(__file__), nxg, edges, (0, 0, 1, 1))


def run_random_rcsp_battery(n: int = 100, seed: int = 20261126) -> dict:
    rng = random.Random(seed)
    agree = 0
    total = 0
    for i in range(n):
        graph = _random_tiny(seed + i, n_nodes=5, p=0.45)
        eids = list(graph.edges.keys())
        if len(eids) < 2:
            continue
        o, d = rng.sample(eids, 2)
        times = {e: graph.edges[e].free_flow_time_s for e in eids}
        energies = {e: graph.edges[e].length_m / 1000.0 * 0.12 for e in eids}
        B = rng.uniform(0.05, 2.0)

        def time_of(e):
            return times[e]

        def energy_of(e):
            return energies[e]

        ref = enumerate_best_path(graph, o, d, time_of=time_of, energy_of=energy_of, budget_kwh=B)
        sol = energy_constrained_shortest_path(graph, o, d, time_of=time_of, energy_of=energy_of, budget_kwh=B)
        total += 1
        if ref.status == "infeasible" and sol.status == "infeasible":
            agree += 1
        elif ref.status == "ok" and sol.status == "ok":
            if abs(ref.time_s - sol.time_s) <= 1e-6 and abs(ref.energy_kwh - sol.energy_kwh) <= 1e-6:
                agree += 1
    out = {
        "status": "ok",
        "n": total,
        "agree": agree,
        "agree_fraction": agree / total if total else 0.0,
        "seed": seed,
    }
    atomic_write_json(project_root() / "results" / "stage3" / "rcsp_battery.json", out)
    return out
