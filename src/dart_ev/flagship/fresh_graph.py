"""Fresh reachable-graph reconstruction and semantic comparison."""

from __future__ import annotations

import hashlib
import json

from dart_ev.realism.online import CostView, build_graph_only


def reachable_representation(graph, sources):
    """Normalize source-reachable states, arc multiplicities, samples, terminals."""
    if isinstance(sources, dict):
        start = sorted(set(sources.values()))
    else:
        start = sorted(set(sources))
    seen = set(start)
    stack = list(start)
    arcs = []
    while stack:
        state = stack.pop()
        for movement in graph.outgoing[state].values():
            target = movement.arc.target
            arcs.append((
                graph.states[state],
                graph.states[target],
                tuple(int(x) for x in movement.arc.samples),
            ))
            if target not in seen:
                seen.add(target)
                stack.append(target)
    terminals = sorted(
        (graph.states[state], tuple(sorted(graph.terminals[state])))
        for state in seen if graph.terminals[state]
    )
    payload = {
        "states": sorted(graph.states[state] for state in seen),
        "arcs": sorted(arcs),
        "terminals": terminals,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    payload["digest"] = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    payload["n_reachable"] = len(seen)
    return payload


def expand_fresh(footprint, field, origins, budget, step, limits, *, traffic="historical"):
    """Rebuild the reachable graph from the current absolute field and sources."""
    built = build_graph_only(
        footprint, field, origins, budget, step, limits, traffic=traffic)
    representation = reachable_representation(built["graph"], built["sources"])
    return built, representation


def compare_representations(left, right):
    mismatches = []
    for key in ("states", "arcs", "terminals"):
        if left.get(key) != right.get(key):
            mismatches.append(key)
    return mismatches


def expand_counts(footprint, field, origins, budget, step, limits, *, traffic="historical"):
    view = CostView(footprint, field, step, budget, traffic)
    roots = {("start:" + edge, 0) for edge in origins}
    states, arcs, terminals = view.expand(roots, limits)
    return {"n_states": len(states), "n_arcs": len(arcs), "n_terminals": len(terminals)}
