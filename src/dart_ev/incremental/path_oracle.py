"""STEP 02 path-enumeration oracle — independent of Inverse.compile and Index.

Complements ``forward_oracle`` (SOC sweep + reachability) and
``reference.full_direct`` (direct reverse DP). This module enumerates every
legal arc path on the finite DAG and prices each path by forward sample
simulation.
"""

from __future__ import annotations


def simulate_samples(samples, battery, capacity, reserve):
    """Apply ordered signed samples; return arrival charge or None if infeasible."""
    if not reserve <= battery <= capacity:
        return None
    charge = battery
    for sample in samples:
        charge -= sample
        if charge < reserve:
            return None
        charge = min(capacity, charge)
    return charge


def path_feasible(graph, source, arc_ids, battery):
    """True iff the arc sequence is legal from ``source`` at ``battery``."""
    capacity, reserve = graph.grid.capacity_wh, graph.grid.reserve_wh
    if not reserve <= battery <= capacity:
        return False
    state, charge = source, battery
    for arc_id in arc_ids:
        movement = graph.outgoing[state].get(arc_id)
        if movement is None:
            return False
        charge = simulate_samples(movement.arc.samples, charge, capacity, reserve)
        if charge is None:
            return False
        state = movement.arc.target
    return True


def path_min_start(graph, source, arc_ids):
    """Minimum starting charge in [reserve, capacity] that completes ``arc_ids``."""
    capacity, reserve = graph.grid.capacity_wh, graph.grid.reserve_wh
    for battery in range(reserve, capacity + 1):
        if path_feasible(graph, source, arc_ids, battery):
            return battery
    return None


def enumerate_arc_paths(graph, source, *, max_paths=250_000):
    """DFS every finite DAG path from ``source`` (time-expanded arcs advance)."""
    paths = []
    stack = [(source, ())]
    while stack:
        state, arc_ids = stack.pop()
        paths.append((state, arc_ids))
        if len(paths) > max_paths:
            raise RuntimeError(f"path enumeration exceeded max_paths={max_paths}")
        for arc_id, movement in graph.outgoing[state].items():
            stack.append((movement.arc.target, arc_ids + (arc_id,)))
    return paths


def path_enumeration_thresholds(graph, source, *, max_paths=250_000):
    """Exact per-site thresholds by enumerating and pricing every legal path."""
    reserve = graph.grid.reserve_wh
    best = {}
    for state, arc_ids in enumerate_arc_paths(graph, source, max_paths=max_paths):
        for site in graph.terminals[state]:
            need = reserve if not arc_ids else path_min_start(graph, source, arc_ids)
            if need is None:
                continue
            if site not in best or need < best[site]:
                best[site] = need
    return best


def known_charge_decision(thresholds, battery, j, reserve, capacity):
    """Known-charge service: at least ``j`` distinct sites at ``battery``."""
    if not reserve <= battery <= capacity:
        return {"status": "invalid_battery", "feasible_sites": 0}
    feasible = sum(1 for need in thresholds.values() if need <= battery)
    if feasible >= j:
        return {"status": "ok", "feasible_sites": feasible}
    return {"status": "insufficient_sites", "feasible_sites": feasible}
