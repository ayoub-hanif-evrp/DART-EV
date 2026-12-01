"""Independent direct-inverse all-site reference for bounded inputs."""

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
