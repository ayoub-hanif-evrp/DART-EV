"""Independent forward certificate for distinct-site charge thresholds.

This module applies raw ordered samples. It must not import inverse transforms,
``reverse_steps``, Index labels, or precompiled energy requirements.
"""

from __future__ import annotations

from dart_ev.flagship.independent_forward import apply_samples, replay_witness


def _state_id(graph, source):
    return graph.state(source) if hasattr(graph, "state") else int(source)


def propagate_max_charge(graph, source, start):
    """Largest reachable charge per state, plus one predecessor witness map.

    Higher charge dominates lower charge at the same time-state because each
    feasible sample update is monotone under reserve rejection and capacity clip.
    Outgoing arcs continue after a terminal is recorded.
    """
    capacity = int(graph.grid.capacity_wh)
    reserve = int(graph.grid.reserve_wh)
    source = _state_id(graph, source)
    start = int(start)
    n = len(graph.states)
    best = [None] * n
    pred = [None] * n
    sites = {}
    if start < reserve or start > capacity:
        return {"sites": sites, "best": best, "pred": pred, "source": source}
    best[source] = start
    order = sorted(range(n), key=lambda s: (graph.states[s][1], s))
    for state in order:
        charge = best[state]
        if charge is None:
            continue
        for site in graph.terminals[state]:
            if site not in sites:
                sites[site] = state
        for arc_id, movement in graph.outgoing[state].items():
            arrival = apply_samples(movement.arc.samples, charge, capacity, reserve)
            if arrival is None:
                continue
            target = movement.arc.target
            if best[target] is None or arrival > best[target]:
                best[target] = arrival
                pred[target] = (state, arc_id)
    return {"sites": sites, "best": best, "pred": pred, "source": source}


class ProbeCache:
    """Cache site-set probes by source and starting charge on one fresh graph."""

    def __init__(self, graph):
        self.graph = graph
        self._sites = {}
        self._full = {}

    def result(self, source, charge):
        source = _state_id(self.graph, source)
        key = (source, int(charge))
        hit = self._full.get(key)
        if hit is None:
            hit = propagate_max_charge(self.graph, source, charge)
            self._full[key] = hit
            self._sites[key] = frozenset(hit["sites"])
        return hit

    def sites_at(self, source, charge):
        source = _state_id(self.graph, source)
        key = (source, int(charge))
        cached = self._sites.get(key)
        if cached is None:
            cached = frozenset(self.result(source, charge)["sites"])
            self._sites[key] = cached
        return cached

    def witness_arcs(self, source, charge, site):
        hit = self.result(source, charge)
        terminal = hit["sites"].get(site)
        if terminal is None:
            raise ValueError("site is not reachable at this charge")
        arcs = []
        state = terminal
        source = hit["source"]
        while state != source:
            prev = hit["pred"][state]
            if prev is None:
                raise ValueError("broken independent witness predecessor")
            state, arc_id = prev
            arcs.append(arc_id)
        arcs.reverse()
        return arcs


def certify_ranks(graph, source, ranks, sites, k, cache: ProbeCache | None = None):
    """Certify ordered thresholds and retained site identities.

    ``ranks`` is a length-k list of thresholds or None. ``sites`` aligns with
    finite ranks. Ties are accepted when the retained site is feasible at q and
    infeasible at q-1.
    """
    cache = cache or ProbeCache(graph)
    reserve = int(graph.grid.reserve_wh)
    capacity = int(graph.grid.capacity_wh)
    errors = []
    finite = [(j, q, site) for j, (q, site) in enumerate(zip(ranks, sites), start=1) if q is not None]
    for j, q, site in finite:
        q = int(q)
        reached = cache.sites_at(source, q)
        if len(reached) < j:
            errors.append({"kind": "rank_count", "rank": j, "q": q, "n_sites": len(reached)})
        if site not in reached:
            errors.append({"kind": "site_infeasible", "rank": j, "q": q, "site": site})
        if q - 1 >= reserve:
            below = cache.sites_at(source, q - 1)
            if len(below) >= j:
                errors.append({"kind": "rank_not_minimal", "rank": j, "q": q, "n_below": len(below)})
            if site in below:
                errors.append({"kind": "site_not_minimal", "rank": j, "q": q, "site": site})
        try:
            arcs = cache.witness_arcs(source, q, site)
            replay_witness(graph, source, q, arcs, site)
        except ValueError as err:
            errors.append({"kind": "witness", "rank": j, "q": q, "site": site, "error": str(err)})
    missing_from = len(finite) + 1
    if missing_from <= k:
        at_cap = cache.sites_at(source, capacity)
        for j in range(missing_from, k + 1):
            if len(at_cap) >= j:
                errors.append({"kind": "missing_rank_available", "rank": j, "n_sites": len(at_cap)})
    return errors
