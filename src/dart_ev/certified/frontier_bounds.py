"""Optimistic lower bounds via frontier virtual terminals (STEP 06–07)."""

from __future__ import annotations

from dart_ev.certified.resource_envelopes import (
    BOUND_BASELINE,
    optimistic_sites_at,
    site_max_terminal_layer,
)
from dart_ev.incremental.energy import INF
from dart_ev.incremental.index import Label


def _order_states(model, states):
    """Decreasing time (children before parents), stable by state id."""
    return sorted(states, key=lambda s: (model.layer(s), s), reverse=True)


def compute_lower_rows(materialized, *, bound_policy=BOUND_BASELINE):
    """Per-state lower labels under the chosen frontier policy.

    Unexpanded frontier states receive virtual labels of ``r`` for optimistic
    sites (baseline inventory, or site_time-filtered). Expanded states use
    exact inverses on all discovered successors and real terminals. Virtual
    arcs never appear.
    """
    model = materialized.model
    reserve = model.reserve_wh
    layer_index = (
        site_max_terminal_layer(model) if bound_policy != BOUND_BASELINE else None
    )
    rows = {}
    for state in _order_states(model, materialized.reached):
        if state not in materialized.expanded:
            sites = optimistic_sites_at(
                model, state, bound_policy, layer_index=layer_index
            )
            rows[state] = {site: Label(site, reserve, None) for site in sites}
            continue
        row = materialized.expanded[state]
        candidates = {site: Label(site, reserve, None) for site in row.terminals}
        for succ in row.successors:
            child = rows.get(succ.target, {})
            for label in child.values():
                need = succ.inverse.requirement(label.need_wh)
                if need is INF:
                    continue
                old = candidates.get(label.site)
                if old is None or need < old.need_wh or (
                    need == old.need_wh and old.arc_id is not None and succ.arc_id < old.arc_id
                ):
                    candidates[label.site] = Label(label.site, need, succ.arc_id)
        rows[state] = candidates
    return rows


def per_site_lower_at(rows, source):
    source_row = rows.get(int(source), {})
    return {site: lab.need_wh for site, lab in source_row.items()}


def ranked_values(per_site, k):
    """Order statistics; missing ranks are INF (None)."""
    finite = sorted(v for v in per_site.values() if v is not INF)
    out = []
    for j in range(1, k + 1):
        out.append(finite[j - 1] if j <= len(finite) else INF)
    return out
