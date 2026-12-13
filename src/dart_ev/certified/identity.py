"""Canonical model and request identity (STEP 14R-A)."""

from __future__ import annotations

import hashlib
import json

from dart_ev.certified.contracts import CertifiedRequest
from dart_ev.incremental.schema import digest as schema_digest

IDENTITY_SCHEMA = 2


def graph_topology_payload(graph):
    """Full finite DAG topology for digest (not counts-only)."""
    grid = graph.grid
    states = [[i, loc, layer] for i, (loc, layer) in enumerate(graph.states)]
    arcs = []
    for arc_id in sorted(graph.arcs):
        arc = graph.arcs[arc_id].arc
        arcs.append([arc_id, arc.source, arc.target, list(arc.samples)])
    terminals = []
    for state_id, sites in enumerate(graph.terminals):
        if sites:
            terminals.append([state_id, sorted(int(s) for s in sites)])
    return {
        "identity_schema": IDENTITY_SCHEMA,
        "revision": graph.revision,
        "grid": [
            grid.start_s,
            grid.deadline_s,
            grid.step_s,
            grid.capacity_wh,
            grid.reserve_wh,
        ],
        "states": states,
        "arcs": arcs,
        "terminals": terminals,
    }


def compute_model_digest(graph) -> str:
    return schema_digest(graph_topology_payload(graph))


def compute_request_digest(
    request: CertifiedRequest,
    model_digest: str,
    *,
    source_physical_key=None,
) -> str:
    payload = {
        "identity_schema": IDENTITY_SCHEMA,
        "source": int(request.source),
        "k": int(request.k),
        "mode": request.mode.value if hasattr(request.mode, "value") else request.mode,
        "epsilon_ticks": int(request.epsilon_ticks),
        "starting_charge": request.starting_charge,
        "j": request.j,
        "max_expansions": request.max_expansions,
        "max_seconds": request.max_seconds,
        "units": request.units,
        "bound_policy": request.bound_policy,
        "model_digest": model_digest,
    }
    if source_physical_key is not None:
        loc, layer = source_physical_key[0], int(source_physical_key[1])
        payload["source_physical_key"] = [loc, layer]
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()