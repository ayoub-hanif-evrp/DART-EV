"""Versioned certificate serialization (STEP 08)."""

from __future__ import annotations

import json
from copy import deepcopy

from dart_ev.certified.contracts import (
    CertifiedRequest,
    CertifiedResult,
    RankInterval,
    SolveMode,
    WitnessRoute,
)

CERTIFICATE_FORMAT = "dart-ev-cert-v1"
# Identity digests use ``dart_ev.certified.identity`` schema v2 (topology + full request).
IDENTITY_SCHEMA = 2
PROOF_REFS = (
    "dart-ev-cert-static-proof-v1",
    "dart-ev-cert-envelopes-v1",
)


def request_to_dict(request: CertifiedRequest) -> dict:
    return {
        "source": request.source,
        "k": request.k,
        "mode": request.mode.value if isinstance(request.mode, SolveMode) else request.mode,
        "epsilon_ticks": request.epsilon_ticks,
        "starting_charge": request.starting_charge,
        "j": request.j,
        "max_expansions": request.max_expansions,
        "max_seconds": request.max_seconds,
        "units": request.units,
        "bound_policy": request.bound_policy,
    }


def request_from_dict(data: dict) -> CertifiedRequest:
    return CertifiedRequest(
        source=int(data["source"]),
        k=int(data["k"]),
        mode=SolveMode(data["mode"]),
        epsilon_ticks=int(data.get("epsilon_ticks", 0)),
        starting_charge=data.get("starting_charge"),
        j=data.get("j"),
        max_expansions=data.get("max_expansions"),
        max_seconds=data.get("max_seconds"),
        units=data.get("units", "integer_wh_ticks"),
        bound_policy=data.get("bound_policy", "baseline"),
    )


def build_certificate(graph, request: CertifiedRequest, result: CertifiedResult) -> dict:
    """Assemble a checkable certificate from a solver result.

    Includes materialization IDs from diagnostics so a checker can rebuild H
    without trusting status flags alone.
    """
    diag = result.diagnostics or {}
    expanded = list(diag.get("expanded_state_ids", []))
    frontier = list(diag.get("frontier_state_ids", []))
    return {
        "format": CERTIFICATE_FORMAT,
        "identity_schema": IDENTITY_SCHEMA,
        "proof_refs": list(PROOF_REFS),
        "units": request.units,
        "reference_step_s": graph.grid.step_s,
        "model_revision": result.model_revision,
        "model_digest": result.model_digest,
        "request_digest": result.request_digest,
        "request": request_to_dict(request),
        "claim": {
            "status": result.status,
            "mode": result.mode,
            "k": result.k,
            "ranks": [
                {
                    "rank": r.rank,
                    "lower": r.lower,
                    "upper": r.upper,
                    "exact": r.exact,
                    "tolerance_met": r.tolerance_met,
                }
                for r in result.ranks
            ],
            "witnesses": [
                {
                    "site": w.site,
                    "threshold_wh": w.threshold_wh,
                    "arc_ids": list(w.arc_ids),
                    "terminal_state": w.terminal_state,
                    "terminal_physical_key": (
                        (diag.get("witness_terminal_physical_keys") or [None] * len(result.witnesses))[i]
                    ),
                    "witness_kind": (
                        "exact_minimal"
                        if result.status in {"EXACT", "INSUFFICIENT_SITES"}
                        else "feasible_upper"
                    ),
                }
                for i, w in enumerate(result.witnesses)
            ],
            "known_charge": deepcopy(result.known_charge),
            "stop_reason": result.stop_reason,
        },
        "materialization": {
            "bound_policy": diag.get("bound_policy", request.bound_policy),
            "source_physical_key": diag.get("source_physical_key"),
            "expanded_physical_keys": diag.get("expanded_physical_keys"),
            "frontier_physical_keys": diag.get("frontier_physical_keys"),
            "expanded_states": expanded,
            "frontier_states": frontier,
            "expanded_count": result.expanded_states,
            "frontier_count": result.frontier_states,
            "generated_movements": result.generated_movements,
            "iterations": result.iterations,
            "L_site": {str(k): v for k, v in (diag.get("L_site") or {}).items()},
            "U_site": {str(k): v for k, v in (diag.get("U_site") or {}).items()},
        },
    }


def certificate_to_json(cert: dict) -> str:
    return json.dumps(cert, sort_keys=True, separators=(",", ":"))


def certificate_from_json(text: str) -> dict:
    return json.loads(text)


def mutate_certificate(cert: dict, path: tuple, value) -> dict:
    """Deep-copy and set a dotted path for mutation tests."""
    out = deepcopy(cert)
    cur = out
    for key in path[:-1]:
        cur = cur[key]
    cur[path[-1]] = value
    return out
