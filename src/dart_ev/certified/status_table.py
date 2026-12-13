"""Status-by-mode truth table for dart-ev-cert-v1 (STEP 14R-D1).

Normative companion to ``docs/research_v2/PROBLEM_CONTRACT.md`` §2–3.
"""

from __future__ import annotations

from dart_ev.certified.contracts import SolveMode

# Result statuses the solver/checker may emit.
KNOWN_STATUSES = frozenset({
    "EXACT",
    "INSUFFICIENT_SITES",
    "TOLERANCE_MET",
    "CERTIFIED_UNREACHABLE",
    "CERTIFIED_FEASIBLE",
    "CERTIFIED_INSUFFICIENT",
    "RESOURCE_LIMIT",
    "UNRESOLVED",
    "INVALID_BATTERY",
    "INVALID_REQUEST",
})

# Mode → allowed statuses (incompatible pairs are rejected).
STATUS_BY_MODE = {
    SolveMode.EXACT.value: frozenset({
        "EXACT",
        "INSUFFICIENT_SITES",
        "RESOURCE_LIMIT",
        "UNRESOLVED",
        "INVALID_REQUEST",
    }),
    SolveMode.TOLERANCE.value: frozenset({
        "TOLERANCE_MET",
        "CERTIFIED_UNREACHABLE",
        "RESOURCE_LIMIT",
        "UNRESOLVED",
        "INVALID_REQUEST",
    }),
    SolveMode.KNOWN_CHARGE.value: frozenset({
        "CERTIFIED_FEASIBLE",
        "CERTIFIED_INSUFFICIENT",
        "INVALID_BATTERY",
        "RESOURCE_LIMIT",
        "UNRESOLVED",
        "INVALID_REQUEST",
    }),
}

# Witness obligations (distinct-site, matching finite uppers / feasible at b).
WITNESS_POLICY = {
    "EXACT": "all_finite_uppers_exact",
    "INSUFFICIENT_SITES": "finite_prefix_exact",
    "TOLERANCE_MET": "all_finite_uppers_feasible",
    "CERTIFIED_FEASIBLE": "j_distinct_feasible_at_battery",
    "CERTIFIED_UNREACHABLE": "none",
    "CERTIFIED_INSUFFICIENT": "none",
    "RESOURCE_LIMIT": "present_only",
    "UNRESOLVED": "present_only",
    "INVALID_BATTERY": "none",
    "INVALID_REQUEST": "none",
}
