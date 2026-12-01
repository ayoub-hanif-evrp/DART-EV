"""Independent search over explicit state and battery pairs on tiny graphs."""


def reachable_forward(graph, source, battery):
    """Explore forward without an inverse, label pruning, or repair logic."""
    capacity, reserve = graph.grid.capacity_wh, graph.grid.reserve_wh
    if not reserve <= battery <= capacity:
        return set()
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
