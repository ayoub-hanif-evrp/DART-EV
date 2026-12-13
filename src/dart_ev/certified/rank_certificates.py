"""Rank / tolerance / known-charge certificate decisions (STEP 06)."""

from __future__ import annotations

from dart_ev.certified.contracts import RankInterval, SolveMode
from dart_ev.certified.frontier_bounds import ranked_values
from dart_ev.incremental.energy import INF


def build_rank_intervals(lower_site, upper_site, k, epsilon_ticks=0):
    L = ranked_values(lower_site, k)
    U = ranked_values(upper_site, k)
    ranks = []
    for j in range(1, k + 1):
        lo, up = L[j - 1], U[j - 1]
        exact = (lo is not INF and up is not INF and lo == up) or (lo is INF and up is INF)
        # lo=INF and up=INF means certified missing rank
        tol = False
        if up is not INF and lo is not INF and (up - lo) <= epsilon_ticks:
            tol = True
        ranks.append(RankInterval(rank=j, lower=lo, upper=up, exact=exact, tolerance_met=tol))
    return ranks


def exact_service_complete(ranks, k):
    if len(ranks) < k:
        return False
    return all(r.exact for r in ranks[:k])


def tolerance_service_complete(ranks, k):
    for r in ranks[:k]:
        if r.lower is INF and r.upper is INF:
            continue  # certified missing
        if not r.tolerance_met:
            return False
    return True


def known_charge_decision(ranks, battery, j, reserve, capacity):
    if type(battery) is not int or not reserve <= battery <= capacity:
        return {"status": "INVALID_BATTERY", "battery_wh": battery, "j": j}
    if j < 1 or j > len(ranks):
        return {"status": "INVALID_REQUEST", "battery_wh": battery, "j": j}
    interval = ranks[j - 1]
    lo, up = interval.lower, interval.upper
    # Certified missing j-th site (L=U=∞): no battery reaches j distinct sites.
    if lo is INF and up is INF:
        return {
            "status": "CERTIFIED_INSUFFICIENT",
            "battery_wh": battery,
            "j": j,
            "L_j": lo,
            "U_j": up,
            "reason": "rank_missing",
        }
    if lo is not INF and battery < lo:
        return {
            "status": "CERTIFIED_INSUFFICIENT",
            "battery_wh": battery,
            "j": j,
            "L_j": lo,
            "U_j": up,
        }
    if up is not INF and battery >= up:
        return {
            "status": "CERTIFIED_FEASIBLE",
            "battery_wh": battery,
            "j": j,
            "L_j": lo,
            "U_j": up,
        }
    return {
        "status": "UNRESOLVED",
        "battery_wh": battery,
        "j": j,
        "L_j": lo,
        "U_j": up,
    }


def mode_satisfied(mode, ranks, k, known=None):
    if mode == SolveMode.EXACT:
        return exact_service_complete(ranks, k)
    if mode == SolveMode.TOLERANCE:
        return tolerance_service_complete(ranks, k)
    if mode == SolveMode.KNOWN_CHARGE:
        return known is not None and known["status"] in {
            "CERTIFIED_INSUFFICIENT",
            "CERTIFIED_FEASIBLE",
            "INVALID_BATTERY",
        }
    raise ValueError(f"unknown mode {mode}")


def result_status(mode, ranks, k, known=None, *, stopped_incomplete=False, resource_limit=False):
    if resource_limit and stopped_incomplete:
        return "RESOURCE_LIMIT"
    if mode == SolveMode.EXACT:
        if exact_service_complete(ranks, k):
            finite = sum(1 for r in ranks[:k] if r.lower is not INF)
            if finite < k:
                return "INSUFFICIENT_SITES"
            return "EXACT"
        return "UNRESOLVED"
    if mode == SolveMode.TOLERANCE:
        if tolerance_service_complete(ranks, k):
            if all(r.lower is INF for r in ranks[:k]):
                return "CERTIFIED_UNREACHABLE"
            return "TOLERANCE_MET"
        return "UNRESOLVED"
    if mode == SolveMode.KNOWN_CHARGE:
        if known is None:
            return "UNRESOLVED"
        if known["status"] == "INVALID_BATTERY":
            return "INVALID_BATTERY"
        if known["status"] == "CERTIFIED_INSUFFICIENT":
            return "CERTIFIED_INSUFFICIENT"
        if known["status"] == "CERTIFIED_FEASIBLE":
            return "CERTIFIED_FEASIBLE"
        return "UNRESOLVED"
    return "UNRESOLVED"
