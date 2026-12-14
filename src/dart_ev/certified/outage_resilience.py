"""Outage-resilient charging accessibility (STEP 15A).

Under the strictly defined model where up to ``f`` distinct physical charging
sites may be disabled, outages are known before route selection, and road
transitions / travel times / energy costs are unaffected:

    R_outage(k, f, x, D) = R_(k+f)(x, D)
    Delta_R(k, f, x, D)  = R_(k+f)(x, D) - R_(k)(x, D)

when both ranks are finite; otherwise premiums are undefined / infinite as
specified below.

This is an elementary order-statistic identity, not a physical safety claim.
It does not cover correlated road/power failures, en-route discovery, queues,
capacity, multi-stop charging, or adaptive policies.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Any, Iterable, Mapping, Sequence

from dart_ev.certified.contracts import RankInterval
from dart_ev.incremental.energy import INF
from dart_ev.incremental.graph import Batch, Graph
from dart_ev.incremental.index import Index


# ---------------------------------------------------------------------------
# Theory (elementary proof sketch)
# ---------------------------------------------------------------------------
#
# Let distinct reachable sites at origin x under inventory D be ordered by
# finite thresholds R_(1) ≤ … ≤ R_(S).  Sites with no finite threshold do not
# appear in the order statistics (missing ranks are +∞).
#
# Fix k ≥ 1 and f ≥ 0.  For an outage set F ⊂ D with |F| ≤ f, write
# R_k(x, D \ F) for the k-th order statistic on the remaining inventory.
#
# Claim: max_{|F|≤f} R_k(x, D \ F) = R_(k+f)(x, D)   (both sides +∞ if S < k+f).
#
# Proof.  If S < k+f then every outage of size ≤ f leaves fewer than k finite
# sites whenever the adversary removes f reachable sites that participate in
# the top-(k+f-1) ranks, so the worst-case k-th threshold is +∞, matching
# R_(k+f)=+∞.  Assume S ≥ k+f and all of R_(1),…,R_(k+f) finite.
# Let F* be the f sites realizing R_(1),…,R_(f).  Then the remaining order
# statistics begin at R_(f+1),… so the k-th remaining value is R_(k+f).
# For any other F with |F|≤f, at most f of the first k+f sites are removed,
# so at least k of {sites of R_(1),…,R_(k+f)} survive; the k-th surviving
# threshold among them is ≤ R_(k+f).  Hence the maximum equals R_(k+f). ∎
#
# Certified intervals: with L_j ≤ R_(j) ≤ U_j, a safe premium interval is
#   [max(0, L_(k+f) − U_(k)), U_(k+f) − L_(k)]
# when all four bounds are finite; if the baseline rank-k upper (or the
# requirement itself) is infinite, the premium is undefined (no ∞−∞).


@dataclass(frozen=True, slots=True)
class OutageRequirement:
    """Exact or certified outage requirement / premium at one (k, f)."""

    k: int
    f: int
    rank_needed: int  # k+f
    r_k: int | None
    r_outage: int | None
    delta_r: int | None
    status: str  # ok | insufficient_sites | undefined_premium | infinite_baseline
    note: str = ""


@dataclass(frozen=True, slots=True)
class PremiumInterval:
    """Safe certified premium interval (may be empty if inconsistent)."""

    k: int
    f: int
    lower: int | None
    upper: int | None
    status: str  # exact_proxy | interval | undefined | insufficient_sites
    note: str = ""


def _finite(value) -> bool:
    return value is not INF and value is not None


def order_statistic(thresholds: Sequence[int | None] | Mapping[Any, int | None], j: int):
    """Return R_(j) from a per-site map or an already-sorted rank list.

    ``thresholds`` may be:
    - mapping site → threshold (INF/None skipped as unreachable), or
    - sequence of rank thresholds where index 0 is R_(1).
    Missing ranks are INF (None).
    """
    if j < 1:
        raise ValueError("rank j must be ≥ 1")
    if isinstance(thresholds, Mapping):
        finite = sorted(v for v in thresholds.values() if _finite(v))
        return finite[j - 1] if j <= len(finite) else INF
    # Sequence: treat as rank list R_(1).. ; INF pads allowed.
    if j > len(thresholds):
        return INF
    value = thresholds[j - 1]
    return value if _finite(value) else INF


def r_outage_from_ranks(thresholds, k: int, f: int):
    """R_outage(k,f) = R_(k+f)."""
    if k < 1 or f < 0:
        raise ValueError("require k≥1 and f≥0")
    return order_statistic(thresholds, k + f)


def delta_r_from_ranks(thresholds, k: int, f: int) -> OutageRequirement:
    """Delta_R with explicit ∞ / undefined handling."""
    if k < 1 or f < 0:
        raise ValueError("require k≥1 and f≥0")
    r_k = order_statistic(thresholds, k)
    r_out = order_statistic(thresholds, k + f)
    # R_k = ∞ ⇒ R_(k+f) = ∞ on the same inventory; never subtract infinities.
    if not _finite(r_k):
        return OutageRequirement(
            k=k, f=f, rank_needed=k + f, r_k=INF, r_outage=INF, delta_r=None,
            status="infinite_baseline",
            note="baseline R_k infinite; do not subtract infinities",
        )
    if not _finite(r_out):
        return OutageRequirement(
            k=k, f=f, rank_needed=k + f, r_k=r_k, r_outage=INF, delta_r=None,
            status="insufficient_sites",
            note="R_(k+f) infinite; outage requirement / premium infinite",
        )
    return OutageRequirement(
        k=k, f=f, rank_needed=k + f, r_k=r_k, r_outage=r_out,
        delta_r=r_out - r_k, status="ok",
    )


def premium_interval_from_rank_intervals(
    ranks: Sequence[RankInterval], k: int, f: int
) -> PremiumInterval:
    """Safe premium interval [L_(k+f)-U_k, U_(k+f)-L_k] ∩ [0, ∞)."""
    if k < 1 or f < 0:
        raise ValueError("require k≥1 and f≥0")
    need = k + f
    if len(ranks) < need:
        # Too few supplied intervals is a computation/input gap, not a proved
        # site-cardinality insufficiency on the underlying inventory.
        return PremiumInterval(
            k=k, f=f, lower=None, upper=None, status="not_computed",
            note=f"only {len(ranks)} ranks provided; need {need}",
        )
    base = ranks[k - 1]
    out = ranks[need - 1]
    L_k, U_k = base.lower, base.upper
    L_o, U_o = out.lower, out.upper

    if not _finite(L_k) and not _finite(U_k):
        return PremiumInterval(
            k=k, f=f, lower=None, upper=None, status="undefined",
            note="baseline rank missing (L=U=∞); premium undefined",
        )
    if not _finite(L_o) and not _finite(U_o):
        return PremiumInterval(
            k=k, f=f, lower=None, upper=None, status="insufficient_sites",
            note="outage rank missing; premium infinite / undefined",
        )
    if not (_finite(L_k) and _finite(U_k) and _finite(L_o) and _finite(U_o)):
        return PremiumInterval(
            k=k, f=f, lower=None, upper=None, status="undefined",
            note="incomplete interval bounds; refuse ∞ arithmetic",
        )

    lo = L_o - U_k
    up = U_o - L_k
    # Intersect with nonnegative premiums.
    lo = max(0, lo)
    if up < 0:
        return PremiumInterval(
            k=k, f=f, lower=None, upper=None, status="undefined",
            note="empty after nonnegative intersection",
        )
    if lo > up:
        return PremiumInterval(
            k=k, f=f, lower=None, upper=None, status="undefined",
            note="inconsistent interval after nonnegative intersection",
        )
    status = "exact_proxy" if (base.exact and out.exact and lo == up) else "interval"
    return PremiumInterval(k=k, f=f, lower=lo, upper=up, status=status)


def physical_sites(graph: Graph) -> set[int]:
    sites: set[int] = set()
    for terms in graph.terminals:
        sites |= set(terms)
    return sites


def disable_sites_batch(graph: Graph, sites: Iterable[int]) -> Batch:
    """Batch that disables every occurrence of the given physical site IDs."""
    wanted = set(sites)
    toggles = []
    for state, terms in enumerate(graph.terminals):
        for site in wanted:
            if site in terms:
                toggles.append((state, site, False))
    return Batch(terminals=tuple(toggles))


def enable_sites_batch(graph: Graph, sites: Iterable[int]) -> Batch:
    wanted = set(sites)
    toggles = []
    for state, terms in enumerate(graph.terminals):
        for site in wanted:
            # Re-enable only if currently absent — caller tracks original presence.
            if site not in terms:
                toggles.append((state, site, True))
    return Batch(terminals=tuple(toggles))


def site_threshold_map(graph: Graph, source: int) -> dict[int, int]:
    """Exact per-site thresholds via all-site Index."""
    index = Index(graph, max(1, len(physical_sites(graph))), all_sites=True)
    return {lab.site: lab.need_wh for lab in index.labels(source)}


def rank_list_from_site_map(site_map: Mapping[int, int], k_max: int) -> list:
    return [order_statistic(site_map, j) for j in range(1, k_max + 1)]


def worst_case_r_k_by_enumeration(
    graph: Graph, source: int, k: int, f: int, *, site_map=None
) -> tuple[object, object, dict]:
    """Independently recompute max_{|F|≤f} R_k(D\\F) by enumerating outage sets.

    Returns (worst_r_k, identity_r_outage, diagnostics).
    Mutates ``graph`` transiently but restores terminal eligibility.
    """
    if k < 1 or f < 0:
        raise ValueError("require k≥1 and f≥0")
    sites = sorted(physical_sites(graph))
    if site_map is None:
        site_map = site_threshold_map(graph, source)
    identity = r_outage_from_ranks(site_map, k, f)

    # Record original eligibility to restore exactly.
    original = [set(terms) for terms in graph.terminals]
    # INF is None in this codebase — do not use None as an "unset" sentinel.
    worst_set = False
    worst = INF
    worst_F = ()
    n_sets = 0
    # |F| from 0..f (empty outage included).
    for size in range(0, f + 1):
        for F in combinations(sites, size):
            n_sets += 1
            batch = disable_sites_batch(graph, F)
            if batch.terminals:
                graph.apply(batch)
            reduced = site_threshold_map(graph, source)
            r_k = order_statistic(reduced, k)
            # Restore
            restore = []
            for state, terms in enumerate(original):
                cur = graph.terminals[state]
                for site in terms - cur:
                    restore.append((state, site, True))
                for site in cur - terms:
                    restore.append((state, site, False))
            if restore:
                graph.apply(Batch(terminals=tuple(restore)))
            # Compare: +∞ beats every finite value.
            if not worst_set:
                worst, worst_F, worst_set = r_k, F, True
            elif not _finite(r_k):
                worst, worst_F = INF, F
            elif _finite(worst) and r_k > worst:
                worst, worst_F = r_k, F

    match = (not _finite(worst) and not _finite(identity)) or (
        _finite(worst) and _finite(identity) and worst == identity
    )
    return worst, identity, {
        "n_outage_sets": n_sets,
        "n_sites": len(sites),
        "worst_F": list(worst_F),
        "match": match,
        "site_map": {str(s): v for s, v in sorted(site_map.items())},
    }


def outage_row_from_site_map(
    site_map: Mapping[int, int], source_id, k: int, f: int, **extra
) -> dict[str, Any]:
    req = delta_r_from_ranks(site_map, k, f)
    return {
        "source": source_id,
        "k": k,
        "f": f,
        "rank_needed": req.rank_needed,
        "R_k": req.r_k,
        "R_outage": req.r_outage,
        "Delta_R": req.delta_r,
        "status": req.status,
        "n_reachable_sites": sum(1 for v in site_map.values() if _finite(v)),
        "note": req.note,
        **extra,
    }
