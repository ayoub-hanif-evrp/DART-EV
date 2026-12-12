"""Deterministic refinement loop with budgets (STEP 06 / Prop. R1–R2)."""

from __future__ import annotations

from time import perf_counter

from dart_ev.certified.contracts import SolveMode, WitnessRoute
from dart_ev.certified.frontier_bounds import (
    compute_lower_rows,
    per_site_lower_at,
    ranked_values,
)
from dart_ev.certified.resource_envelopes import BOUND_BASELINE, BOUND_POLICIES
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.rank_certificates import (
    build_rank_intervals,
    known_charge_decision,
    mode_satisfied,
    result_status,
)
from dart_ev.certified.witness_bounds import (
    compute_upper_rows,
    per_site_upper_at,
    reconstruct_witness,
    top_k_upper_sites,
)
from dart_ev.incremental.energy import INF


def _request_digest(request, model):
    import hashlib

    raw = (
        f"{request.source}|{request.k}|{request.mode.value}|"
        f"{request.epsilon_ticks}|{request.starting_charge}|{request.j}|"
        f"{getattr(request, 'bound_policy', BOUND_BASELINE)}|{model.digest()}"
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def _nest_lower(prev, fresh):
    """Pointwise max in the extended order (nondecreasing; finite < ∞).

    A site that disappears from the fresh relaxation becomes ∞ (omitted), which
    is an increase over any prior finite optimistic lower.
    """
    out = {}
    for site in set(prev) | set(fresh):
        old = prev.get(site, INF)
        cur = fresh.get(site, INF)
        if old is INF:
            val = cur
        elif cur is INF:
            val = INF
        else:
            val = max(old, cur)
        if val is not INF:
            out[site] = val
    return out


def _nest_upper(prev, fresh):
    """Pointwise min for finite uppers (nonincreasing). Expansion only adds paths."""
    out = dict(fresh)
    for site, old in prev.items():
        if old is INF:
            continue
        cur = out.get(site, INF)
        if cur is not INF:
            out[site] = min(old, cur)
    return out


def refine(model, request):
    """Run lazy expansion until the mode is certified or a budget stops us."""
    policy = getattr(request, "bound_policy", BOUND_BASELINE) or BOUND_BASELINE
    if policy not in BOUND_POLICIES:
        raise ValueError(f"unknown bound_policy {policy}")
    started = perf_counter()
    H = MaterializedSubgraph(model, request.source)
    prev_L = {}
    prev_U = {}
    iterations = 0
    stop_reason = "complete"
    resource_limit = False
    history = []
    ranks = []
    known = None
    L_site = {}
    U_site = {}
    upper_rows = {}

    H.expand(request.source)

    while True:
        iterations += 1
        lower_rows = compute_lower_rows(H, bound_policy=policy)
        upper_rows = compute_upper_rows(H)
        fresh_L = per_site_lower_at(lower_rows, request.source)
        fresh_U = per_site_upper_at(upper_rows, request.source)
        L_site = _nest_lower(prev_L, fresh_L)
        U_site = _nest_upper(prev_U, fresh_U)
        prev_L, prev_U = dict(L_site), dict(U_site)

        ranks = build_rank_intervals(
            L_site, U_site, request.k, epsilon_ticks=request.epsilon_ticks
        )
        known = None
        if request.mode == SolveMode.KNOWN_CHARGE:
            battery = request.starting_charge
            j = request.j if request.j is not None else request.k
            known = known_charge_decision(
                ranks, battery, j, model.reserve_wh, model.capacity_wh
            )

        history.append({
            "iteration": iterations,
            "expanded": H.n_expanded,
            "frontier": H.n_frontier,
            "bound_policy": policy,
            "L_ranks": [r.lower for r in ranks],
            "U_ranks": [r.upper for r in ranks],
            "fresh_L_ranks": ranked_values(fresh_L, request.k),
            "fresh_U_ranks": ranked_values(fresh_U, request.k),
        })

        if mode_satisfied(request.mode, ranks, request.k, known):
            stop_reason = "certified"
            break

        if request.max_expansions is not None and H.n_expanded >= request.max_expansions:
            stop_reason = "max_expansions"
            resource_limit = True
            break
        if request.max_seconds is not None and (perf_counter() - started) >= request.max_seconds:
            stop_reason = "max_seconds"
            resource_limit = True
            break

        nxt = H.pick_frontier()
        if nxt is None:
            stop_reason = "fully_expanded"
            break
        H.expand(nxt)

    incomplete = not mode_satisfied(request.mode, ranks, request.k, known)
    status = result_status(
        request.mode, ranks, request.k, known,
        stopped_incomplete=incomplete,
        resource_limit=resource_limit and incomplete,
    )

    witnesses = []
    for _need, site in top_k_upper_sites(U_site, request.k):
        try:
            wit = reconstruct_witness(H, upper_rows, request.source, site)
            witnesses.append(WitnessRoute(
                site=wit["site"],
                threshold_wh=wit["threshold_wh"],
                arc_ids=wit["arc_ids"],
                terminal_state=wit["terminal_state"],
            ))
        except ValueError:
            continue

    elapsed_ms = (perf_counter() - started) * 1000.0
    return {
        "status": status,
        "ranks": ranks,
        "witnesses": witnesses,
        "known_charge": known,
        "H": H,
        "iterations": iterations,
        "stop_reason": stop_reason,
        "history": history,
        "L_site": L_site,
        "U_site": U_site,
        "request_digest": _request_digest(request, model),
        "model_digest": model.digest(),
        "timings_ms": {"total_ms": round(elapsed_ms, 6)},
        "incomplete": incomplete,
        "resource_limit": resource_limit,
        "bound_policy": policy,
    }
