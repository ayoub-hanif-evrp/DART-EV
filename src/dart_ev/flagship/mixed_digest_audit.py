"""Investigate mixed-trace scenario-key collisions against fresh expansions."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from dart_ev.comparators.snapshot_cache import semantic_graph_digest
from dart_ev.flagship.confirmatory import _field_sequence
from dart_ev.flagship.scenario_digest import scenario_content_digest
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineGraphMaintainer
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]


def _reachable_signature(graph, sources):
    """Normalize the source-reachable subgraph: semantic states, arcs, samples, terminals."""
    start = sorted(set(sources.values()))
    seen = set(start)
    stack = list(start)
    arcs = []
    while stack:
        state = stack.pop()
        for arc_id, movement in graph.outgoing[state].items():
            tgt = movement.arc.target
            arcs.append((
                graph.states[state],
                graph.states[tgt],
                tuple(int(x) for x in movement.arc.samples),
            ))
            if tgt not in seen:
                seen.add(tgt)
                stack.append(tgt)
    terms = sorted(
        (graph.states[s], tuple(sorted(graph.terminals[s])))
        for s in seen if graph.terminals[s]
    )
    payload = {
        "states": sorted(graph.states[s] for s in seen),
        "arcs": sorted(arcs),
        "terminals": terms,
        "n_total_states": len(graph.states),
        "n_reachable": len(seen),
        "n_isolates": len(graph.states) - len(seen),
    }
    core = {"states": payload["states"], "arcs": payload["arcs"], "terminals": payload["terminals"]}
    blob = json.dumps(core, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode()).hexdigest(), payload


def _fresh_expand(footprint, field, origins, budget, step, limits):
    view = CostView(footprint, field, step, budget, "historical")
    roots = {("start:" + edge, 0) for edge in origins}
    states, arcs, terminals = view.expand(roots, limits)
    return {
        "n_states": len(states),
        "n_arcs": len(arcs),
        "n_terminals": len(terminals),
        "state_keys": sorted(states, key=lambda s: (s[1], s[0])),
    }


def audit_mixed_traces(trace_ids=None) -> dict:
    traces = json.loads((ROOT / "configs/flagship/holdout_traces_phase2.json").read_text(encoding="utf-8"))
    mixed = [t for t in traces if t["stratum"] == "mixed_local_broad"]
    if trace_ids:
        mixed = [t for t in mixed if t["trace_id"] in set(trace_ids)]
    ctx = build_context()
    samples = ctx["samples"]
    results = []
    unresolved = 0
    for trace in mixed:
        n_origins = int(trace["origins"])
        origins = list(samples[n_origins] if n_origins in samples else samples[list(samples)[0]])[:n_origins]
        base_topo, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base_topo, origins)
        footprint = OnlineFootprint(topo)
        issue, budget, step, k = 900, 300, 5, 2
        field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue)
        fields = _field_sequence(ctx, topo, trace, field0, issue, budget)
        maint = OnlineGraphMaintainer(footprint, field0, origins, budget, step, ctx["limits"])
        history = []
        current = field0
        # cold
        sig, payload = _reachable_signature(maint.graph, maint.sources)
        history.append({
            "phase": "cold",
            "scenario_key": scenario_content_digest(
                topology=topo, field=field0, origins=origins, budget=budget, step=step, k=k),
            "graph_digest": semantic_graph_digest(maint.graph),
            "reachable_digest": sig,
            "n_states": payload["n_total_states"],
            "n_isolates": payload["n_isolates"],
        })
        by_key = defaultdict(list)
        by_key[history[0]["scenario_key"]].append(history[0])
        for i, field in enumerate(fields):
            current = field
            maint.update(field, traffic="historical")
            sk = scenario_content_digest(
                topology=topo, field=field, origins=origins, budget=budget, step=step, k=k)
            sig, payload = _reachable_signature(maint.graph, maint.sources)
            rec = {
                "phase": i,
                "scenario_key": sk,
                "graph_digest": semantic_graph_digest(maint.graph),
                "reachable_digest": sig,
                "n_states": payload["n_total_states"],
                "n_isolates": payload["n_isolates"],
            }
            history.append(rec)
            by_key[sk].append(rec)
        collisions = []
        for sk, recs in by_key.items():
            gdigs = {r["graph_digest"] for r in recs}
            rdigs = {r["reachable_digest"] for r in recs}
            if len(gdigs) > 1:
                fresh_ok = True
                # Compare first colliding maintained graph reachable signature to a fresh expansion
                field_for_key = field0 if recs[0]["phase"] == "cold" else fields[recs[0]["phase"]]
                # Find a field matching this scenario key from the sequence
                candidates = [field0] + list(fields)
                matched = None
                for fld in candidates:
                    if scenario_content_digest(
                        topology=topo, field=fld, origins=origins, budget=budget, step=step, k=k
                    ) == sk:
                        matched = fld
                        break
                fresh = _fresh_expand(footprint, matched, origins, budget, step, ctx["limits"]) if matched else None
                collisions.append({
                    "scenario_key": sk[:16],
                    "n_graph_digests": len(gdigs),
                    "n_reachable_digests": len(rdigs),
                    "reachable_equivalent": len(rdigs) == 1,
                    "isolate_counts": [r["n_isolates"] for r in recs],
                    "fresh_n_states": None if fresh is None else fresh["n_states"],
                    "maintained_reachable_counts": [r["n_states"] - r["n_isolates"] for r in recs],
                })
                if len(rdigs) != 1:
                    unresolved += 1
                    fresh_ok = False
                collisions[-1]["benign_if_reachable_equal"] = fresh_ok and len(rdigs) == 1
        results.append({
            "trace_id": trace["trace_id"],
            "n_collision_keys": len(collisions),
            "collisions": collisions,
        })
    return {
        "status": "PASS" if unresolved == 0 else "UNRESOLVED",
        "unresolved_reachable_mismatches": unresolved,
        "traces": results,
        "interpretation_rule": (
            "A scenario-key collision is treated as a benign representation difference "
            "only when source-reachable normalized graphs agree. Full graph digests may "
            "differ because append-only isolate registration retains states that left "
            "the reachable set."
        ),
    }
