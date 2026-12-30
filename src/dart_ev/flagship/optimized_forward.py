"""Benchmark-only forward threshold search.

The original independent checker in ``independent_certificate`` is left
unchanged. This variant reuses a time order, stores only maximum attainable
charge, and does not retain predecessor arrays.
"""

from __future__ import annotations

from dart_ev.flagship.independent_forward import apply_samples


def _state_id(graph, source):
    return graph.state(source) if hasattr(graph, "state") else int(source)


class OptimizedForward:
    """Time-ordered max-charge propagation for threshold-only queries."""

    def __init__(self, graph):
        self.graph = graph
        self.revision = getattr(graph, "revision", None)
        self.n_states = len(graph.states)
        self.order = sorted(range(self.n_states), key=lambda s: (graph.states[s][1], s))
        self.capacity = int(graph.grid.capacity_wh)
        self.reserve = int(graph.grid.reserve_wh)
        self._sites = {}
        self._counts = {}

    def stale(self, graph) -> bool:
        return (
            graph is not self.graph
            or getattr(graph, "revision", None) != self.revision
            or len(graph.states) != self.n_states
        )

    def refresh(self, graph):
        if self.stale(graph):
            self.__init__(graph)
        return self

    def _propagate(self, source, start):
        source = _state_id(self.graph, source)
        start = int(start)
        key = (source, start)
        cached = self._sites.get(key)
        if cached is not None:
            return cached
        if start < self.reserve or start > self.capacity:
            empty = frozenset()
            self._sites[key] = empty
            self._counts[key] = 0
            return empty
        best = [None] * self.n_states
        best[source] = start
        seen = set()
        for state in self.order:
            charge = best[state]
            if charge is None:
                continue
            seen.update(self.graph.terminals[state])
            for movement in self.graph.outgoing[state].values():
                arrival = apply_samples(movement.arc.samples, charge, self.capacity, self.reserve)
                if arrival is None:
                    continue
                target = movement.arc.target
                if best[target] is None or arrival > best[target]:
                    best[target] = arrival
        reached = frozenset(seen)
        self._sites[key] = reached
        self._counts[key] = len(reached)
        return reached

    def site_count(self, source, start, need=None):
        """Number of distinct sites reachable at ``start``.

        If ``need`` is given, counting may stop once that many sites are seen.
        A partial count is never stored as a complete answer.
        """
        source = _state_id(self.graph, source)
        start = int(start)
        key = (source, start)
        if key in self._counts:
            return self._counts[key]
        if start < self.reserve or start > self.capacity:
            return 0
        if need is None:
            return len(self._propagate(source, start))
        best = [None] * self.n_states
        best[source] = start
        seen = set()
        for state in self.order:
            charge = best[state]
            if charge is None:
                continue
            for site in self.graph.terminals[state]:
                seen.add(site)
                if len(seen) >= need:
                    return len(seen)
            for movement in self.graph.outgoing[state].values():
                arrival = apply_samples(movement.arc.samples, charge, self.capacity, self.reserve)
                if arrival is None:
                    continue
                target = movement.arc.target
                if best[target] is None or arrival > best[target]:
                    best[target] = arrival
        return len(seen)

    def sites_at(self, source, start):
        return self._propagate(source, start)

    def ranks(self, source, k):
        reachable = self.site_count(source, self.capacity)
        ranks = []
        for rank in range(1, k + 1):
            if reachable < rank:
                ranks.append(None)
                continue
            lo, hi = self.reserve, self.capacity
            while lo < hi:
                mid = (lo + hi) // 2
                if self.site_count(source, mid, need=rank) >= rank:
                    hi = mid
                else:
                    lo = mid + 1
            ranks.append(lo)
        return ranks
