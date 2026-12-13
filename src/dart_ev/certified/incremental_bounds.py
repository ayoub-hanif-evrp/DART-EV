"""Incremental lower/upper DP maintenance (STEP 14R-C1 / 14R-D1.7).

Retains complete ``compute_lower_rows`` / ``compute_upper_rows`` as the
independent reference.

Default ``signature_stopping=True``: reverse-temporal worklist. A parent is
scheduled only when a child's bound signature changes (Prop. I1').
``signature_stopping=False`` retains the ancestor-closure ablation (14R-C).
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field

from dart_ev.certified.frontier_bounds import compute_lower_rows, per_site_lower_at
from dart_ev.certified.resource_envelopes import (
    BOUND_BASELINE,
    optimistic_sites_at,
    resolve_site_terminal_layers,
)
from dart_ev.certified.witness_bounds import compute_upper_rows, per_site_upper_at
from dart_ev.incremental.energy import INF
from dart_ev.incremental.index import Label


def _label_sig(row: dict) -> tuple:
    return tuple(sorted((site, lab.need_wh, lab.arc_id) for site, lab in row.items()))


def _virtual_row(model, state, policy, layer_index):
    sites = optimistic_sites_at(model, state, policy, layer_index=layer_index)
    return {site: Label(site, model.reserve_wh, None) for site in sites}


def _exact_lower_row(model, expanded_row, child_rows):
    reserve = model.reserve_wh
    candidates = {site: Label(site, reserve, None) for site in expanded_row.terminals}
    for succ in expanded_row.successors:
        child = child_rows.get(succ.target, {})
        for label in child.values():
            need = succ.inverse.requirement(label.need_wh)
            if need is INF:
                continue
            old = candidates.get(label.site)
            if old is None or need < old.need_wh or (
                need == old.need_wh and old.arc_id is not None and succ.arc_id < old.arc_id
            ):
                candidates[label.site] = Label(label.site, need, succ.arc_id)
    return candidates


def _exact_upper_row(model, expanded_row, child_rows):
    reserve = model.reserve_wh
    candidates = {site: Label(site, reserve, None) for site in expanded_row.terminals}
    for succ in expanded_row.successors:
        child = child_rows.get(succ.target, {})
        for label in child.values():
            need = succ.inverse.requirement(label.need_wh)
            if need is INF:
                continue
            old = candidates.get(label.site)
            if old is None or need < old.need_wh or (
                need == old.need_wh and old.arc_id is not None and succ.arc_id < old.arc_id
            ):
                candidates[label.site] = Label(label.site, need, succ.arc_id)
    return candidates


@dataclass
class IncrementalBoundEngine:
    """Maintains per-state lower/upper rows under expansion."""

    materialized: object
    bound_policy: str = BOUND_BASELINE
    lower_rows: dict = field(default_factory=dict)
    upper_rows: dict = field(default_factory=dict)
    predecessors: dict = field(default_factory=dict)  # child -> set(parents)
    stats: dict = field(default_factory=dict)
    signature_stopping: bool = True
    _layer_index: dict | None = None

    def __post_init__(self):
        self.stats = {
            "full_recomputes": 0,
            "incremental_updates": 0,
            "rows_recomputed": 0,
            "propagation_visits": 0,
            "signature_changes": 0,
            "closure_size": 0,
            "signature_stopped": 0,
        }
        self._layer_index = resolve_site_terminal_layers(
            self.materialized.model, self.bound_policy
        )
        self.rebuild_full()

    def rebuild_full(self):
        """Reference path: complete DP recomputation."""
        H = self.materialized
        self.lower_rows = compute_lower_rows(H, bound_policy=self.bound_policy)
        self.upper_rows = compute_upper_rows(H)
        self.predecessors = {}
        for state, row in H.expanded.items():
            for succ in row.successors:
                self.predecessors.setdefault(succ.target, set()).add(state)
        self.stats["full_recomputes"] += 1
        return self.lower_rows, self.upper_rows

    def _recompute_state_lower(self, state):
        H = self.materialized
        model = H.model
        if state not in H.expanded:
            return _virtual_row(model, state, self.bound_policy, self._layer_index)
        return _exact_lower_row(model, H.expanded[state], self.lower_rows)

    def _recompute_state_upper(self, state):
        H = self.materialized
        model = H.model
        if state not in H.expanded:
            return {}
        return _exact_upper_row(model, H.expanded[state], self.upper_rows)

    def _ancestor_closure(self, state):
        affected = {state}
        queue = [state]
        while queue:
            cur = queue.pop()
            for parent in self.predecessors.get(cur, ()):
                if parent not in affected:
                    affected.add(parent)
                    queue.append(parent)
        return affected

    def after_expand(self, state):
        """Update bounds after ``state`` was newly expanded."""
        H = self.materialized
        state = int(state)
        row = H.expanded[state]
        for succ in row.successors:
            self.predecessors.setdefault(succ.target, set()).add(state)
            if succ.target not in H.expanded and succ.target not in self.lower_rows:
                self.lower_rows[succ.target] = _virtual_row(
                    H.model, succ.target, self.bound_policy, self._layer_index
                )
                self.upper_rows[succ.target] = {}

        closure = self._ancestor_closure(state)
        self.stats["closure_size"] += len(closure)
        self.stats["incremental_updates"] += 1

        if not self.signature_stopping:
            ordered = sorted(
                closure,
                key=lambda s: (H.model.layer(s), s),
                reverse=True,
            )
            for s in ordered:
                self._recompute_and_record(s)
            return self.lower_rows, self.upper_rows

        # Prop. I1': decreasing-layer worklist; stop when signatures are unchanged.
        heap = [(-H.model.layer(state), state)]
        scheduled = {state}
        while heap:
            _, s = heapq.heappop(heap)
            scheduled.discard(s)
            changed = self._recompute_and_record(s)
            if not changed:
                self.stats["signature_stopped"] += 1
                continue
            for parent in self.predecessors.get(s, ()):
                if parent not in scheduled:
                    heapq.heappush(heap, (-H.model.layer(parent), parent))
                    scheduled.add(parent)
        return self.lower_rows, self.upper_rows

    def _recompute_and_record(self, s):
        self.stats["propagation_visits"] += 1
        old_l = _label_sig(self.lower_rows.get(s, {}))
        old_u = _label_sig(self.upper_rows.get(s, {}))
        new_l = self._recompute_state_lower(s)
        new_u = self._recompute_state_upper(s)
        self.lower_rows[s] = new_l
        self.upper_rows[s] = new_u
        self.stats["rows_recomputed"] += 1
        changed = _label_sig(new_l) != old_l or _label_sig(new_u) != old_u
        if changed:
            self.stats["signature_changes"] += 1
        return changed

    def source_bounds(self, source):
        return (
            per_site_lower_at(self.lower_rows, source),
            per_site_upper_at(self.upper_rows, source),
        )


def assert_matches_full(engine: IncrementalBoundEngine):
    """Compare incremental rows to a fresh full recompute (testing)."""
    H = engine.materialized
    full_l = compute_lower_rows(H, bound_policy=engine.bound_policy)
    full_u = compute_upper_rows(H)
    for state in set(full_l) | set(engine.lower_rows):
        if _label_sig(full_l.get(state, {})) != _label_sig(engine.lower_rows.get(state, {})):
            return False, "lower", state
    for state in set(full_u) | set(engine.upper_rows):
        if _label_sig(full_u.get(state, {})) != _label_sig(engine.upper_rows.get(state, {})):
            return False, "upper", state
    return True, None, None
