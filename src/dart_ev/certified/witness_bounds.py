"""Real-path upper bounds and witness reconstruction (STEP 06 / A6 / 14R-C0.4)."""

from __future__ import annotations

from dart_ev.certified.frontier_bounds import _order_states
from dart_ev.incremental.energy import INF
from dart_ev.incremental.index import Label


def compute_upper_rows(materialized):
    """Per-state upper labels using only expanded real terminals and arcs.

    Frontier (unexpanded) states contribute no upper labels. No virtual edges.
    """
    model = materialized.model
    reserve = model.reserve_wh
    rows = {}
    for state in _order_states(model, materialized.reached):
        if state not in materialized.expanded:
            rows[state] = {}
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


def per_site_upper_at(rows, source):
    source_row = rows.get(int(source), {})
    return {site: lab.need_wh for site, lab in source_row.items()}


def replay_materialized(materialized, source, battery, arc_ids):
    """Forward sample-by-sample replay on expanded successors (no Graph rebuild)."""
    model = materialized.model
    reserve, capacity = model.reserve_wh, model.capacity_wh
    if not reserve <= battery <= capacity:
        raise ValueError("witness battery outside [reserve, capacity]")
    state, minimum, charge = int(source), battery, battery
    for arc_id in arc_ids:
        if state not in materialized.expanded:
            raise ValueError("witness arc leaves expanded subgraph")
        movement = None
        for succ in materialized.expanded[state].successors:
            if succ.arc_id == arc_id:
                movement = succ
                break
        if movement is None:
            raise ValueError("witness arc does not leave the current state")
        for demand in movement.samples:
            charge -= demand
            if charge < reserve:
                raise ValueError("witness violates the reserve")
            charge = min(charge, capacity)
            minimum = min(minimum, charge)
        state = movement.target
    return {
        "terminal_state": state,
        "minimum_wh": minimum,
        "final_wh": charge,
    }


def reconstruct_witness(materialized, upper_rows, source, site):
    """Follow upper arc pointers; verify via materialized replay (14R-C0.4)."""
    state = int(source)
    label = upper_rows.get(state, {}).get(site)
    if label is None:
        raise ValueError("no upper label for site")
    initial = label.need_wh
    arc_ids = []
    while label.arc_id is not None:
        if state not in materialized.expanded:
            raise ValueError("witness leaves expanded subgraph")
        movement = None
        for succ in materialized.expanded[state].successors:
            if succ.arc_id == label.arc_id:
                movement = succ
                break
        if movement is None:
            raise ValueError("stale witness arc")
        arc_ids.append(movement.arc_id)
        state = movement.target
        label = upper_rows.get(state, {}).get(site)
        if label is None:
            raise ValueError("stale witness successor")
    if site not in materialized.expanded[state].terminals:
        raise ValueError("stale witness terminal")
    replay = replay_materialized(materialized, source, initial, arc_ids)
    if site not in materialized.expanded[replay["terminal_state"]].terminals:
        raise ValueError("replay terminal mismatch")
    if replay["minimum_wh"] < materialized.model.reserve_wh:
        raise ValueError("replay reserve breach")
    return {
        "site": site,
        "threshold_wh": initial,
        "arc_ids": arc_ids,
        "terminal_state": replay["terminal_state"],
        "replay": replay,
    }


def top_k_upper_sites(upper_at_source, k):
    ranked = sorted(
        ((need, site) for site, need in upper_at_source.items() if need is not INF),
        key=lambda t: (t[0], t[1]),
    )[:k]
    return ranked
