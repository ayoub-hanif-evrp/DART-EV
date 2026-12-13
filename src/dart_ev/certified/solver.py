"""Public ``solve`` API for the minimal certified lazy solver (STEP 06)."""

from __future__ import annotations

from dart_ev.certified.contracts import CertifiedRequest, CertifiedResult, SolveMode
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.refinement import refine
from dart_ev.certified.resource_envelopes import BOUND_BASELINE, BOUND_POLICIES


def solve(graph, request: CertifiedRequest) -> CertifiedResult:
    """Certify ``request`` against fine reference ``graph`` (lazy materialization).

    Does not mutate Index semantics and does not pre-build full DP rows up front.
    Honest ``RESOURCE_LIMIT`` / ``UNRESOLVED`` when budgets stop refinement.
    """
    if not isinstance(request, CertifiedRequest):
        raise TypeError("expected CertifiedRequest")
    if request.k < 1:
        raise ValueError("k must be >= 1")
    if request.mode == SolveMode.TOLERANCE and request.epsilon_ticks < 0:
        raise ValueError("epsilon_ticks must be >= 0")
    if request.mode == SolveMode.KNOWN_CHARGE and request.starting_charge is None:
        raise ValueError("known_charge mode requires starting_charge")
    policy = request.bound_policy or BOUND_BASELINE
    if policy not in BOUND_POLICIES:
        raise ValueError(f"unknown bound_policy {policy}")

    model = GraphReferenceModel(graph)
    raw = refine(model, request)
    H = raw["H"]
    return CertifiedResult(
        status=raw["status"],
        mode=request.mode.value,
        k=request.k,
        ranks=raw["ranks"],
        witnesses=raw["witnesses"],
        known_charge=raw["known_charge"],
        units=request.units,
        model_revision=model.revision,
        request_digest=raw["request_digest"],
        model_digest=raw["model_digest"],
        expanded_states=H.n_expanded,
        frontier_states=H.n_frontier,
        generated_movements=H.generated_movements,
        iterations=raw["iterations"],
        stop_reason=raw["stop_reason"],
        timings_ms=raw["timings_ms"],
        diagnostics={
            "history": raw["history"],
            "L_site": raw["L_site"],
            "U_site": raw["U_site"],
            "incomplete": raw["incomplete"],
            "resource_limit": raw["resource_limit"],
            "bound_policy": raw["bound_policy"],
            "expanded_state_ids": sorted(H.expanded),
            "frontier_state_ids": sorted(H.frontier),
        },
    )
