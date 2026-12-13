"""Admissible resource envelopes and site-time frontier filters (STEP 07).

Candidate constructions (not automatic defaults):

1. ``site_time`` — exclude inventory sites that cannot meet a terminal at or
   after the frontier layer under the fine DAG clock (Prop. F2 light / Graph).
2. ``optimistic_inverse_envelope`` — compact parameter-wise optimistic Inverse
   over a finite family of feasible movement variants (07A). Sound for
   **lower** bounds only; never a witness.

Step 06 ``baseline`` (all inventory sites at ``r``) remains the ablation and
safe fallback. See ``proofs/resource_envelopes.md``.
"""

from __future__ import annotations

from dataclasses import dataclass

from dart_ev.incremental.energy import INF, Inverse


# Bound policies for lower-frontier construction.
BOUND_BASELINE = "baseline"
BOUND_SITE_TIME = "site_time"
# Spatial deadline prune via OnlineFootprint.grid_geometry lower (14R-C4).
BOUND_SPATIAL = "spatial"
BOUND_POLICIES = (BOUND_BASELINE, BOUND_SITE_TIME, BOUND_SPATIAL)


def inverse_feasible(inv: Inverse, reserve: int) -> bool:
    """False when the compiled domain is empty (cutoff < reserve)."""
    return inv.cutoff >= reserve


def optimistic_inverse_envelope(inverses, reserve: int, capacity: int) -> Inverse:
    """Compact optimistic Inverse: min floors/shifts, max cutoff (07A).

    Excludes all-infeasible variants. If none remain, returns an empty-domain
    Inverse. May combine parameters that never coexist — valid only as a lower
    envelope, never as a witness transform.
    """
    feasible = [inv for inv in inverses if inverse_feasible(inv, reserve)]
    if not feasible:
        return Inverse(0, reserve, reserve - 1)
    f_lower = min(inv.floor for inv in feasible)
    h_lower = min(inv.shift for inv in feasible)
    c_upper = max(inv.cutoff for inv in feasible)
    if f_lower > capacity or c_upper < reserve:
        return Inverse(0, reserve, reserve - 1)
    return Inverse(h_lower, f_lower, c_upper)


def inverse_requirement_le(a: Inverse, b: Inverse, reserve: int, capacity: int) -> bool:
    """True iff ``a.requirement(q) <= b.requirement(q)`` for all ``q∈[r,C]``.

    Exact O(1) check on the Inverse PWL breakpoints (floor/shift/cutoff).
    Does **not** scan the battery domain (14R-E).
    """
    points = {int(reserve), int(capacity)}
    for inv in (a, b):
        if inverse_feasible(inv, reserve):
            points.add(min(capacity, max(reserve, int(inv.cutoff))))
            qsw = int(inv.floor) - int(inv.shift)
            for cand in (qsw - 1, qsw, qsw + 1, int(inv.cutoff) + 1):
                if reserve <= cand <= capacity:
                    points.add(cand)
    for q in points:
        fa, fb = a.requirement(q), b.requirement(q)
        if fb is INF:
            continue
        if fa is INF or fa > fb:
            return False
    return True


def inverse_worsens(old: Inverse, new: Inverse, reserve: int, capacity: int) -> bool:
    """New transform is pointwise at least as demanding as old (worsening arc)."""
    return inverse_requirement_le(old, new, reserve, capacity)


def envelope_requirement(envelope: Inverse, q, reserve: int):
    """Evaluate envelope; preserve infinity."""
    if q is INF:
        return INF
    return envelope.requirement(q)


def pointwise_min_requirement(inverses, q, reserve: int):
    """Tighter than the compact envelope; O(|variants|) per query."""
    if q is INF:
        return INF
    best = INF
    for inv in inverses:
        if not inverse_feasible(inv, reserve):
            continue
        need = inv.requirement(q)
        if need is INF:
            continue
        if best is INF or need < best:
            best = need
    return best


def assert_envelope_dominates(inverses, envelope, reserve, capacity):
    """Check F_lower(q) <= F_a(q) for every feasible variant and q in [r,C]."""
    for q in range(reserve, capacity + 1):
        lo = envelope_requirement(envelope, q, reserve)
        for inv in inverses:
            if not inverse_feasible(inv, reserve):
                continue
            fa = inv.requirement(q)
            if fa is INF:
                continue
            if lo is INF or lo > fa:
                return False, q, inv, lo, fa
    return True, None, None, None, None


def site_max_terminal_layer(model) -> dict:
    """Latest terminal layer per site by enumerating ``range(n_states())``.

    **Unsafe on incomplete models** where ``n_states()`` is discovery-dependent
    (e.g. ``ImplicitFineGridModel``). Use ``resolve_site_terminal_layers``.
    """
    best = {}
    for state in range(model.n_states()):
        layer = model.layer(state)
        for site in model.terminals(state):
            prev = best.get(site)
            if prev is None or layer > prev:
                best[site] = layer
    return best


def resolve_site_terminal_layers(model, policy: str) -> dict | None:
    """Admissible site→max-layer index for ``site_time``, or ``None`` for baseline.

    Prefer a model-provided discovery-independent index. Refuse to scan
    ``n_states()`` on incomplete models (would treat undiscovered terminals as
    absent — unsound).
    """
    if policy in {BOUND_BASELINE, BOUND_SPATIAL}:
        return None
    if policy != BOUND_SITE_TIME:
        raise ValueError(f"unknown bound policy {policy}")
    if hasattr(model, "site_terminal_layer_index"):
        return dict(model.site_terminal_layer_index())
    if getattr(model, "states_complete", True) is False:
        raise ValueError(
            "site_time is disabled for incomplete models without "
            "site_terminal_layer_index(); undiscovered terminals must not be "
            "treated as unreachable (STEP 14R-C0.1)"
        )
    return site_max_terminal_layer(model)


def _spatial_deadline_reachable(model, state) -> bool:
    """True unless ``CostView`` reverse lower proves no station by deadline."""
    import math

    view = getattr(model, "view", None)
    if view is None or not hasattr(view, "lower"):
        return True
    if hasattr(model, "physical_key"):
        node, layer = model.physical_key(state)
    else:
        node, layer = model.location(state), model.layer(state)
    if isinstance(node, str) and node.startswith("site:"):
        return True
    edge = node[6:] if isinstance(node, str) and node.startswith("start:") else node
    remaining = view.layers - layer
    return not (view.lower.get(edge, math.inf) > remaining)


def optimistic_sites_at(model, state, policy: str, *, layer_index=None) -> frozenset:
    """Sites allowed as optimistic frontier terminals under ``policy``.

    ``baseline``: full inventory.
    ``site_time``: local terminals + sites with a later terminal layer.
    ``spatial``: baseline inventory, or local-only if geometry proves no
    station is deadline-reachable (OnlineFootprint.grid_geometry).
    """
    if policy == BOUND_BASELINE:
        return frozenset(model.site_inventory)
    if policy == BOUND_SPATIAL:
        state = int(state)
        if _spatial_deadline_reachable(model, state):
            return frozenset(model.site_inventory)
        return frozenset(model.terminals(state))
    if policy != BOUND_SITE_TIME:
        raise ValueError(f"unknown bound policy {policy}")
    state = int(state)
    layer = model.layer(state)
    sites = set(model.terminals(state))
    index = (
        layer_index
        if layer_index is not None
        else resolve_site_terminal_layers(model, policy)
    )
    for site, max_layer in index.items():
        if max_layer > layer:
            sites.add(site)
    return frozenset(sites)

@dataclass
class EnvelopeSmokeStats:
    policy: str
    status: str
    expansions: int
    movements: int
    iterations: int
    total_ms: float
    rank1_gap: int | None  # U-L when both finite at first certified/final snapshot
    stop_reason: str
