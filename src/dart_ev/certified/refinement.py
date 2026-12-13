"""Deterministic refinement loop (STEP 06 / 14R-C).

Supports full DP recomputation (ablation) and incremental bound maintenance,
plus chronological vs certificate-directed frontier policies.
"""

from __future__ import annotations

from time import perf_counter

from dart_ev.certified.bound_compression import COMPRESSION_DEFAULT
from dart_ev.certified.contracts import SolveMode, WitnessRoute
from dart_ev.certified.frontier_bounds import (
    compute_lower_rows,
    per_site_lower_at,
    ranked_values,
)
from dart_ev.certified.frontier_policy import (
    POLICY_CERTIFICATE,
    POLICY_CHRONOLOGICAL,
    pick_certificate_directed,
    pick_chronological,
)
from dart_ev.certified.identity import compute_request_digest
from dart_ev.certified.incremental_bounds import IncrementalBoundEngine, assert_matches_full
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.rank_certificates import (
    build_rank_intervals,
    known_charge_decision,
    mode_satisfied,
    result_status,
)
from dart_ev.certified.resource_envelopes import BOUND_BASELINE, BOUND_POLICIES
from dart_ev.certified.witness_bounds import (
    compute_upper_rows,
    per_site_upper_at,
    reconstruct_witness,
    top_k_upper_sites,
)
from dart_ev.incremental.energy import INF


MAINT_FULL = "full"
MAINT_INCREMENTAL = "incremental"


def _nest_lower(prev, fresh):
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
    out = dict(fresh)
    for site, old in prev.items():
        if old is INF:
            continue
        cur = out.get(site, INF)
        if cur is not INF:
            out[site] = min(old, cur)
    return out


def refine(
    model,
    request,
    *,
    bound_maintenance=MAINT_INCREMENTAL,
    frontier_policy=POLICY_CHRONOLOGICAL,
    verify_incremental=False,
    use_compression=COMPRESSION_DEFAULT,
    seed_expanded=None,
):
    """Run lazy expansion until the mode is certified or a budget stops us."""
    policy = getattr(request, "bound_policy", BOUND_BASELINE) or BOUND_BASELINE
    if policy not in BOUND_POLICIES:
        raise ValueError(f"unknown bound_policy {policy}")
    if bound_maintenance not in {MAINT_FULL, MAINT_INCREMENTAL}:
        raise ValueError(bound_maintenance)
    if frontier_policy not in {POLICY_CHRONOLOGICAL, POLICY_CERTIFICATE}:
        raise ValueError(frontier_policy)
    if use_compression:
        raise ValueError(
            "bound compression is not enabled by default (14R-C2); "
            "all-site rows remain the correctness reference"
        )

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
    lower_rows = {}
    starve = {}
    engine = None
    incr_mismatches = 0

    H.expand(request.source)
    if seed_expanded:
        ordered = sorted(
            {int(s) for s in seed_expanded},
            key=lambda s: (model.layer(s), s),
        )
        progressed = True
        pending = set(ordered)
        pending.discard(int(request.source))
        while pending and progressed:
            progressed = False
            for sid in sorted(pending, key=lambda s: (model.layer(s), s)):
                if sid in H.reached and sid not in H.expanded:
                    H.expand(sid)
                    pending.discard(sid)
                    progressed = True
    if bound_maintenance == MAINT_INCREMENTAL:
        engine = IncrementalBoundEngine(H, bound_policy=policy)
        lower_rows, upper_rows = engine.lower_rows, engine.upper_rows
    else:
        lower_rows = compute_lower_rows(H, bound_policy=policy)
        upper_rows = compute_upper_rows(H)

    while True:
        iterations += 1
        if bound_maintenance == MAINT_FULL:
            lower_rows = compute_lower_rows(H, bound_policy=policy)
            upper_rows = compute_upper_rows(H)
        # incremental rows already updated after expand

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
            "bound_maintenance": bound_maintenance,
            "frontier_policy": frontier_policy,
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

        if frontier_policy == POLICY_CERTIFICATE:
            nxt = pick_certificate_directed(
                H,
                ranks=ranks,
                request=request,
                lower_rows=lower_rows,
                upper_rows=upper_rows,
                starve_counts=starve,
            )
        else:
            nxt = pick_chronological(H)
        if nxt is None:
            stop_reason = "fully_expanded"
            break
        H.expand(nxt)
        if bound_maintenance == MAINT_INCREMENTAL:
            lower_rows, upper_rows = engine.after_expand(nxt)
            if verify_incremental:
                ok, kind, st = assert_matches_full(engine)
                if not ok:
                    incr_mismatches += 1
                    # Fall back to full recompute to keep answer sound
                    lower_rows, upper_rows = engine.rebuild_full()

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
    phys_map = None
    if hasattr(model, "id_to_physical_map"):
        phys_map = {
            str(i): list(k) for i, k in model.id_to_physical_map().items()
            if i in H.expanded or i in H.frontier
        }

    instr = {
        "bound_maintenance": bound_maintenance,
        "frontier_policy": frontier_policy,
        "incremental_stats": dict(engine.stats) if engine else None,
        "incremental_mismatches_repaired": incr_mismatches,
        "physical_state_map": phys_map,
    }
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
        "upper_rows": upper_rows,
        "model_digest": model.digest(),
        "request_digest": compute_request_digest(
            request,
            model.digest(),
            source_physical_key=(
                model.physical_key(request.source)
                if hasattr(model, "physical_key")
                else None
            ),
        ),
        "timings_ms": {"total_ms": round(elapsed_ms, 6)},
        "incomplete": incomplete,
        "resource_limit": resource_limit,
        "bound_policy": policy,
        "instrumentation": instr,
    }
