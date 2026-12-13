"""Public ``solve`` API for the minimal certified lazy solver (STEP 06 / 14R-B)."""

from __future__ import annotations

from dart_ev.certified.contracts import CertifiedRequest, CertifiedResult, SolveMode
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.refinement import refine
from dart_ev.certified.resource_envelopes import BOUND_BASELINE, BOUND_POLICIES


def _validate_request(request: CertifiedRequest):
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


def solve_model(model, request: CertifiedRequest, **refine_kw) -> CertifiedResult:
    """Certify against any fine reference model (explicit or implicit)."""
    _validate_request(request)
    raw = refine(model, request, **refine_kw)
    H = raw["H"]
    diagnostics = {
        "history": raw["history"],
        "L_site": raw["L_site"],
        "U_site": raw["U_site"],
        "incomplete": raw["incomplete"],
        "resource_limit": raw["resource_limit"],
        "bound_policy": raw["bound_policy"],
        "expanded_state_ids": sorted(H.expanded),
        "frontier_state_ids": sorted(H.frontier),
        "instrumentation": raw.get("instrumentation"),
    }
    if hasattr(model, "physical_key"):
        diagnostics["source_physical_key"] = list(model.physical_key(request.source))
        diagnostics["expanded_physical_keys"] = [
            list(model.physical_key(s)) for s in sorted(H.expanded)
        ]
        diagnostics["frontier_physical_keys"] = [
            list(model.physical_key(s)) for s in sorted(H.frontier)
        ]
        diagnostics["witness_terminal_physical_keys"] = [
            list(model.physical_key(w.terminal_state)) for w in raw["witnesses"]
        ]
    if hasattr(model, "generation_report"):
        diagnostics["generation"] = model.generation_report()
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
        diagnostics=diagnostics,
    )


def solve(graph, request: CertifiedRequest) -> CertifiedResult:
    """Certify ``request`` against fine reference ``graph`` (lazy materialization).

    Uses ``GraphReferenceModel`` — an adapter over an already-built ``Graph``.
    For on-demand fine-grid generation without full expand, use ``solve_model``
    with ``ImplicitFineGridModel`` (STEP 14R-B).
    """
    _validate_request(request)
    return solve_model(GraphReferenceModel(graph), request)
