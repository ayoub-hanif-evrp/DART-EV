"""Independent, untimed correctness references for bounded inputs."""

from .energy import INF, reverse_steps


def full_direct(graph):
    """Compute all thresholds by evaluating the direct inverse per site."""
    capacity, reserve = graph.grid.capacity_wh, graph.grid.reserve_wh
    result = [{} for _ in graph.states]
    sites = set().union(*graph.terminals)
    for site in sites:
        for state in graph.order:
            best = reserve if site in graph.terminals[state] else INF
            for movement in graph.outgoing[state].values():
                arc = movement.arc
                need = reverse_steps(arc.samples, result[arc.target].get(site), capacity, reserve)
                if need is not INF and (best is INF or need < best):
                    best = need
            if best is not INF:
                result[state][site] = best
    return result


def reachable_forward(graph, source, battery):
    """Explore explicit (state, battery) pairs without inverse or label pruning."""
    capacity, reserve = graph.grid.capacity_wh, graph.grid.reserve_wh
    pending = [(source, battery)]
    seen = set(pending)
    sites = set()
    while pending:
        state, battery = pending.pop()
        sites.update(graph.terminals[state])
        for movement in graph.outgoing[state].values():
            arc = movement.arc
            charge = battery
            for sample in arc.samples:
                charge -= sample
                if charge < reserve:
                    break
                charge = min(capacity, charge)
            else:
                pair = arc.target, charge
                if pair not in seen:
                    seen.add(pair)
                    pending.append(pair)
    return sites


def forward_thresholds(graph, source):
    result = {}
    for charge in range(graph.grid.reserve_wh, graph.grid.capacity_wh + 1):
        for site in reachable_forward(graph, source, charge):
            result.setdefault(site, charge)
    return result
