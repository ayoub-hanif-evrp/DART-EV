"""Sparse all-site and truncated backward DP with a shared repair scheduler."""

from dataclasses import dataclass, field
from heapq import heapify, heappop, heappush, nsmallest
from operator import attrgetter

from .energy import INF, integer


@dataclass(frozen=True, slots=True)
class Label:
    site: int
    need_wh: int
    arc_id: int | None = field(compare=False)


_order = attrgetter("need_wh", "site")


@dataclass(frozen=True, slots=True)
class RepairStats:
    changed_arcs: int
    changed_terminals: int
    recomputed: int
    changed_signatures: int
    predecessor_touches: int
    max_queue: int


class Index:
    """Owns one mutable graph revision. Callers must serialize access."""

    def __init__(self, graph, k, *, all_sites=False):
        self.graph = graph
        self.k = integer(k, "k", 1)
        self.all_sites = all_sites
        self.rows = [{} for _ in graph.states]
        self._revision = graph.revision
        self._rebuild()

    def _row(self, state):
        graph = self.graph
        reserve = graph.grid.reserve_wh
        candidates = {site: Label(site, reserve, None) for site in graph.terminals[state]}
        for movement in graph.outgoing[state].values():
            arc = movement.arc
            inverse = movement.inverse
            for child in self.rows[arc.target].values():
                need = inverse.requirement(child.need_wh)
                if need is INF:
                    continue
                old = candidates.get(child.site)
                if old is None or need < old.need_wh or (
                    need == old.need_wh and old.arc_id is not None and arc.id < old.arc_id
                ):
                    candidates[child.site] = Label(child.site, need, arc.id)
        if not self.all_sites and len(candidates) > self.k:
            return {item.site: item for item in nsmallest(self.k, candidates.values(), key=_order)}
        return candidates

    def _rebuild(self):
        for state in self.graph.order:
            self.rows[state] = self._row(state)

    def _check_revision(self):
        if self._revision != self.graph.revision:
            raise ValueError("index does not match the current graph revision")

    def apply(self, batch, *, rebuild=False, diagnostics=True):
        """Repair or rebuild on identical patch semantics, including graph mutation."""
        self._check_revision()
        graph = self.graph
        dirty, arcs, terminals = graph.apply(batch)
        self._revision = graph.revision
        if rebuild:
            if not dirty:
                return RepairStats(0, 0, 0, 0, 0, 0)
            if not diagnostics:
                self._rebuild()
                return RepairStats(arcs, terminals, len(graph.states), 0, 0, 0)
            changed = 0
            for state in graph.order:
                row = self._row(state)
                changed += row != self.rows[state]
                self.rows[state] = row
            return RepairStats(arcs, terminals, len(graph.states), changed, 0, 0)
        ranks = graph.rank
        queue = [ranks[state] for state in dirty]
        heapify(queue)
        recomputed = changed = touches = 0
        max_queue = len(queue)
        while queue:
            state = graph.order[heappop(queue)]
            row = self._row(state)
            previous = self.rows[state]
            self.rows[state] = row
            recomputed += 1
            if row != previous:
                changed += 1
                sources = graph.predecessors[state]
                touches += len(sources)
                for predecessor in sources:
                    if predecessor not in dirty:
                        dirty.add(predecessor)
                        heappush(queue, ranks[predecessor])
                max_queue = max(max_queue, len(queue))
        return RepairStats(arcs, terminals, recomputed, changed, touches, max_queue)

    def labels(self, state):
        self._check_revision()
        bucket = self.rows[self.graph.state(state)]
        return nsmallest(self.k, bucket.values(), key=_order)

    def witness(self, state, site):
        self._check_revision()
        graph = self.graph
        state = graph.state(state)
        label = self.rows[state].get(site)
        if label is None:
            raise ValueError("site has no retained label at this state")
        battery = label.need_wh
        initial = battery
        arcs = []
        minimum = battery
        while label.arc_id is not None:
            movement = graph.outgoing[state].get(label.arc_id)
            if movement is None:
                raise ValueError("stale witness arc")
            arc = movement.arc
            for sample in arc.samples:
                battery = min(graph.grid.capacity_wh, battery - sample)
                minimum = min(minimum, battery)
                if battery < graph.grid.reserve_wh:
                    raise ValueError("infeasible witness trace")
            arcs.append(arc.id)
            state = arc.target
            label = self.rows[state].get(site)
            if label is None or battery < label.need_wh:
                raise ValueError("stale witness successor")
        if site not in graph.terminals[state]:
            raise ValueError("stale witness terminal")
        return {
            "site": site,
            "threshold_wh": initial,
            "arrival_s": graph.grid.time(graph.states[state][1]),
            "terminal_state": state,
            "minimum_wh_at_threshold": minimum,
            "final_wh_at_threshold": battery,
            "arc_ids": arcs,
        }

    def query(self, state, battery):
        grid = self.graph.grid
        integer(battery, "initial battery Wh", 0, grid.capacity_wh)
        labels = self.labels(state)
        kth = labels[-1].need_wh if len(labels) == self.k else INF
        return {
            "status": "ok" if kth is not INF and kth <= battery else "unreachable",
            "k": self.k,
            "thresholds_wh": [label.need_wh for label in labels],
            "kth_wh": kth,
            "critical_soc": None if kth is INF else kth / grid.capacity_wh,
            "witnesses": [self.witness(state, label.site) for label in labels if label.need_wh <= battery],
        }
