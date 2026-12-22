"""Independent forward energy model for tiny DAGs.

This module must not import Inverse, Index recurrence, top-k truncation,
or incremental repair. Feasibility is decided by applying ordered signed
samples forward from a candidate starting charge.
"""

from __future__ import annotations


def apply_samples(samples, battery, capacity, reserve):
    """Return arrival charge or None if any sample violates the reserve."""
    charge = int(battery)
    if charge < reserve or charge > capacity:
        return None
    for sample in samples:
        charge -= int(sample)
        if charge < reserve:
            return None
        if charge > capacity:
            charge = capacity
    return charge


def enumerate_site_thresholds(graph, source):
    """Minimum start charge per distinct physical site by SOC sweep + DFS."""
    capacity = graph.grid.capacity_wh
    reserve = graph.grid.reserve_wh
    best = {}
    source = graph.state(source) if hasattr(graph, "state") else source
    for start in range(reserve, capacity + 1):
        stack = [(source, start)]
        seen = set(stack)
        while stack:
            state, charge = stack.pop()
            for site in graph.terminals[state]:
                prev = best.get(site)
                if prev is None or start < prev:
                    best[site] = start
            for movement in graph.outgoing[state].values():
                arrival = apply_samples(movement.arc.samples, charge, capacity, reserve)
                if arrival is None:
                    continue
                pair = (movement.arc.target, arrival)
                if pair not in seen:
                    seen.add(pair)
                    stack.append(pair)
    return best


def enumerate_site_thresholds_at(graph, source, start):
    """Sites reachable from ``source`` when starting with exactly ``start``."""
    capacity = graph.grid.capacity_wh
    reserve = graph.grid.reserve_wh
    reached = set()
    source = graph.state(source) if hasattr(graph, "state") else source
    if start < reserve or start > capacity:
        return reached
    stack = [(source, int(start))]
    seen = set(stack)
    while stack:
        state, charge = stack.pop()
        for site in graph.terminals[state]:
            reached.add(site)
        for movement in graph.outgoing[state].values():
            arrival = apply_samples(movement.arc.samples, charge, capacity, reserve)
            if arrival is None:
                continue
            pair = (movement.arc.target, arrival)
            if pair not in seen:
                seen.add(pair)
                stack.append(pair)
    return reached


def rank_thresholds(site_map, k):
    finite = sorted(site_map.values())
    return finite[:k]


def replay_witness(graph, source, threshold, arc_ids, site):
    """Replay a witness path forward; return dict or raise ValueError."""
    capacity = graph.grid.capacity_wh
    reserve = graph.grid.reserve_wh
    state = graph.state(source) if hasattr(graph, "state") else source
    charge = int(threshold)
    if charge < reserve or charge > capacity:
        raise ValueError("threshold outside [reserve, capacity]")
    prev_layer = graph.states[state][1]
    for arc_id in arc_ids:
        movement = graph.outgoing[state].get(arc_id)
        if movement is None:
            raise ValueError("witness arc missing from current graph")
        target = movement.arc.target
        if graph.states[target][1] <= prev_layer:
            raise ValueError("witness arc does not advance time")
        nxt = apply_samples(movement.arc.samples, charge, capacity, reserve)
        if nxt is None:
            raise ValueError("witness infeasible at declared threshold")
        charge = nxt
        state = target
        prev_layer = graph.states[state][1]
    if site not in graph.terminals[state]:
        raise ValueError("witness does not terminate at the claimed site")
    deadline_layer = (graph.grid.deadline_s - graph.grid.start_s) // graph.grid.step_s
    if graph.states[state][1] > deadline_layer:
        raise ValueError("witness exceeds deadline")
    return {
        "terminal_state": state,
        "arrival_charge": charge,
        "n_arcs": len(arc_ids),
    }
