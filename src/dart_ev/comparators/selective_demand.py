"""Selectively invalidated demand-driven top-k cache (STEP 04A).

Independent of Index / DART-EV maintained rows. Memoizes exact top-k labels
per state with explicit dependency sets, then dirties parents when any
dependency may change. Unsupported structural changes force a full clear.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from heapq import nsmallest
from time import perf_counter_ns

from dart_ev.incremental.energy import INF
from dart_ev.incremental.index import Label, _order


@dataclass
class RowCost:
    dependency_bytes: int = 0
    dirty_marks: int = 0
    invalidations: int = 0
    lazy_recomputes: int = 0
    cache_hits: int = 0
    full_clears: int = 0
    observe_ms: float = 0.0
    recompute_ms: float = 0.0


@dataclass
class _CachedRow:
    labels: dict
    deps_arcs: frozenset
    deps_children: frozenset
    deps_terminals: frozenset
    dirty: bool = False
    version: int = 0


@dataclass
class SelectiveDemandCache:
    """Demand-driven exact top-k with selective invalidation across revisions."""

    graph: object
    k: int
    rows: dict = field(default_factory=dict)
    _depended_by: dict = field(default_factory=dict)
    _revision: int = 0
    _n_states: int = 0
    _row_version: int = 0
    costs: RowCost = field(default_factory=RowCost)

    def __post_init__(self):
        self.k = int(self.k)
        if self.k < 1:
            raise ValueError("k must be >= 1")
        self._revision = self.graph.revision
        self._n_states = len(self.graph.states)

    def clear(self):
        self.rows.clear()
        self._depended_by.clear()
        self.costs.full_clears += 1

    def _structure_guard(self):
        """Online appends / state-list growth are not selectively tracked."""
        if len(self.graph.states) != self._n_states:
            self.clear()
            self._n_states = len(self.graph.states)
            self._revision = self.graph.revision

    def observe_apply(self, dirty_sources, batch=None):
        """Call after ``graph.apply`` with its dirty-source set.

        Conservative: every dirty source and every cached parent that listed a
        dirty child (or a changed outgoing/terminal assumption) is marked.
        """
        started = perf_counter_ns()
        self._structure_guard()
        if self.graph.revision == self._revision and not dirty_sources:
            self.costs.observe_ms += (perf_counter_ns() - started) / 1e6
            return
        seed = {int(s) for s in dirty_sources}
        # Any cached row whose stored outgoing arc set no longer matches reality
        # (e.g. identity-preserving upsert that changed samples at another hop
        # already covered via dirty sources) — also re-check local arcs/terminals.
        for state, row in list(self.rows.items()):
            current_arcs = frozenset(self.graph.outgoing[state])
            current_terms = frozenset(self.graph.terminals[state])
            if row.deps_arcs != current_arcs or row.deps_terminals != current_terms:
                seed.add(state)
        queue = list(seed)
        seen = set()
        while queue:
            state = queue.pop()
            if state in seen:
                continue
            seen.add(state)
            row = self.rows.get(state)
            if row is not None and not row.dirty:
                row.dirty = True
                self.costs.dirty_marks += 1
                self.costs.invalidations += 1
            for parent in self._depended_by.get(state, ()):
                if parent not in seen:
                    queue.append(parent)
        self._revision = self.graph.revision
        self.costs.observe_ms += (perf_counter_ns() - started) / 1e6

    def sync_from_graph(self):
        """If revision moved without ``observe_apply``, clear conservatively."""
        self._structure_guard()
        if self._revision != self.graph.revision:
            self.clear()
            self._revision = self.graph.revision

    def _unlink(self, state, row):
        for child in row.deps_children:
            parents = self._depended_by.get(child)
            if not parents:
                continue
            parents.discard(state)
            if not parents:
                del self._depended_by[child]

    def _link(self, state, children):
        for child in children:
            self._depended_by.setdefault(child, set()).add(state)

    def _compute_row(self, state):
        graph, reserve = self.graph, self.graph.grid.reserve_wh
        deps_arcs = frozenset(graph.outgoing[state])
        deps_terminals = frozenset(graph.terminals[state])
        deps_children = frozenset(
            movement.arc.target for movement in graph.outgoing[state].values()
        )
        candidates = {site: Label(site, reserve, None) for site in graph.terminals[state]}
        for movement in graph.outgoing[state].values():
            arc = movement.arc
            child_row = self.rows[arc.target]
            if child_row.dirty:
                raise RuntimeError("child row dirty during selective recompute")
            for child in child_row.labels.values():
                need = movement.inverse.requirement(child.need_wh)
                if need is INF:
                    continue
                old = candidates.get(child.site)
                if old is None or need < old.need_wh or (
                    need == old.need_wh and old.arc_id is not None and arc.id < old.arc_id
                ):
                    candidates[child.site] = Label(child.site, need, arc.id)
        if len(candidates) > self.k:
            labels = {item.site: item for item in nsmallest(self.k, candidates.values(), key=_order)}
        else:
            labels = candidates
        dep_bytes = (
            24 * (len(deps_arcs) + len(deps_children) + len(deps_terminals) + len(labels))
        )
        self.costs.dependency_bytes += dep_bytes
        self._row_version += 1
        return _CachedRow(
            labels=labels,
            deps_arcs=deps_arcs,
            deps_children=deps_children,
            deps_terminals=deps_terminals,
            dirty=False,
            version=self._row_version,
        )

    def _ensure(self, source):
        self.sync_from_graph()
        source = int(source)
        row = self.rows.get(source)
        if row is not None and not row.dirty:
            self.costs.cache_hits += 1
            return
        seen, order, stack = set(), [], [source]
        while stack:
            state = stack.pop()
            if state in seen:
                continue
            seen.add(state)
            order.append(state)
            for movement in self.graph.outgoing[state].values():
                target = movement.arc.target
                if target not in seen:
                    stack.append(target)
        for state in sorted(order, key=lambda s: self.graph.rank[s]):
            existing = self.rows.get(state)
            if existing is not None and not existing.dirty:
                continue
            started = perf_counter_ns()
            if existing is not None:
                self._unlink(state, existing)
            fresh = self._compute_row(state)
            self.rows[state] = fresh
            self._link(state, fresh.deps_children)
            self.costs.lazy_recomputes += 1
            self.costs.recompute_ms += (perf_counter_ns() - started) / 1e6

    def labels(self, source):
        self._ensure(source)
        return nsmallest(self.k, self.rows[source].labels.values(), key=_order)

    def thresholds(self, source):
        return [(label.need_wh, label.site) for label in self.labels(source)]

    def witness(self, source, site):
        self._ensure(source)
        graph, state = self.graph, source
        label = self.rows[state].labels.get(site)
        if label is None:
            raise ValueError("site has no selective-demand label at this state")
        battery, initial, minimum, arc_ids = label.need_wh, label.need_wh, label.need_wh, []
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
            arc_ids.append(arc.id)
            state = arc.target
            label = self.rows[state].labels.get(site)
            if label is None or battery < label.need_wh:
                raise ValueError("stale witness successor")
        if site not in graph.terminals[state]:
            raise ValueError("stale witness terminal")
        return {
            "site": site,
            "threshold_wh": initial,
            "arc_ids": arc_ids,
            "terminal_state": state,
            "arrival_s": graph.grid.time(graph.states[state][1]),
            "minimum_wh_at_threshold": minimum,
            "final_wh_at_threshold": battery,
        }

    def memory_rows(self):
        return sum(1 for row in self.rows.values() if not row.dirty)
