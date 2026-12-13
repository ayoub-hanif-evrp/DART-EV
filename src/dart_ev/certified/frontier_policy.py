"""Frontier selection policies (STEP 14R-C3).

Chronological expansion remains the ablation. Certificate-directed policies
only change *order*; completeness requires starvation prevention (Prop. P1).
"""

from __future__ import annotations

from dart_ev.certified.contracts import SolveMode
from dart_ev.incremental.energy import INF


POLICY_CHRONOLOGICAL = "chronological"
POLICY_CERTIFICATE = "certificate_directed"
FRONTIER_POLICIES = (POLICY_CHRONOLOGICAL, POLICY_CERTIFICATE)


def pick_chronological(materialized):
    return materialized.pick_frontier()


def _unresolved_rank_cutoff(ranks, mode, request):
    """Battery/rank focus for known-charge; else first unresolved exact/tol gap."""
    if mode == SolveMode.KNOWN_CHARGE:
        j = request.j if request.j is not None else request.k
        j = max(1, min(j, len(ranks)))
        return j, request.starting_charge
    for r in ranks:
        if mode == SolveMode.EXACT and not r.exact:
            return r.rank, None
        if mode == SolveMode.TOLERANCE and not (
            (r.lower is INF and r.upper is INF) or r.tolerance_met
        ):
            return r.rank, None
    return request.k, None


def pick_certificate_directed(materialized, *, ranks, request, lower_rows, upper_rows, starve_counts):
    """Prioritize frontier states that feed unresolved lower/upper ranks.

    Starvation: any frontier state ignored ``|frontier|`` times is forced next
    (deterministic by layer, state id among starved).
    """
    frontier = list(materialized.frontier)
    if not frontier:
        return None
    model = materialized.model
    # Starvation prevention
    for s in frontier:
        starve_counts[s] = starve_counts.get(s, 0) + 1
    starved = [s for s in frontier if starve_counts[s] >= max(1, len(frontier))]
    if starved:
        choice = min(starved, key=lambda s: (model.layer(s), s))
        starve_counts[choice] = 0
        return choice

    mode = request.mode
    focus_rank, battery = _unresolved_rank_cutoff(ranks, mode, request)
    # Sites that currently form the optimistic top-k lower or missing uppers
    L = {}
    U = {}
    src = int(request.source)
    if src in lower_rows:
        L = {site: lab.need_wh for site, lab in lower_rows[src].items()}
    if src in upper_rows:
        U = {site: lab.need_wh for site, lab in upper_rows[src].items()}
    finite_L = sorted((v, s) for s, v in L.items() if v is not INF)
    top_sites = {s for _, s in finite_L[:focus_rank]}
    missing_upper = {s for s in top_sites if U.get(s, INF) is INF}

    def score(state):
        # Prefer frontier states whose virtual/exact labels touch focus sites
        row = lower_rows.get(state, {})
        hit = sum(1 for site in row if site in top_sites or site in missing_upper)
        # Known-charge: prefer states that could still lower U toward battery
        kc = 0
        if battery is not None and state in upper_rows:
            for site, lab in upper_rows[state].items():
                if lab.need_wh is not INF and lab.need_wh > battery:
                    kc += 1
        # Lower layer first among ties (earlier time), then state id
        return (-hit, -kc, model.layer(state), state)

    choice = min(frontier, key=score)
    starve_counts[choice] = 0
    return choice
