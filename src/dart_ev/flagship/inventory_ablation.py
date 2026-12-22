"""Supplementary S=10 top-k versus all-site repair on frozen control edits.

This panel is outside the primary timing set. Both methods return the same
k=2 thresholds. All-site retention keeps every reachable site label.
"""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter_ns

from dart_ev.flagship.validation_campaign import _digest_thresholds, _ms, _pad_thresholds
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
TRACES = ROOT / "configs" / "flagship" / "validation_v1" / "traces.json"
OUT = ROOT / "results" / "flagship" / "validation_v1" / "inventory_ablation"


def _run(trace, *, all_sites: bool, rebuild: bool) -> dict:
    ctx = build_context()
    origins = list(trace["origins"])
    base, placement = _site_topology(ctx, 10, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, origins)
    footprint = OnlineFootprint(topo)
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    fields = []
    for spec in trace["events"]:
        if spec is None:
            fields.append(field0)
        else:
            event = {"edges": list(spec["edges"]), "on": spec["on"], "off": spec["off"], "speed": spec["speed"]}
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900, (), event))
    t0 = perf_counter_ns()
    holder = OnlineIndex(
        footprint, field0, origins, 300, 5, ctx["limits"], k=2, all_sites=all_sites)
    cold = {
        o: _pad_thresholds([lab.need_wh for lab in holder.index.labels(src)], 2)
        for o, src in holder.sources.items()
    }
    retained = sum(len(row) for row in holder.index.rows)
    n_states = len(holder.index.graph.states)
    digests = [_digest_thresholds(cold)]
    recomputed = 0
    for field in fields:
        st = holder.update(field, traffic="historical", rebuild=rebuild)
        recomputed += int(st.get("recomputed") or 0)
        ans = {
            o: _pad_thresholds([lab.need_wh for lab in holder.index.labels(src)], 2)
            for o, src in holder.sources.items()
        }
        digests.append(_digest_thresholds(ans))
    life = _ms(t0)
    return {
        "status": "ok",
        "trace_id": trace["trace_id"],
        "all_sites": all_sites,
        "rebuild": rebuild,
        "lifecycle_ms": round(life, 3),
        "retained_labels_sum": retained,
        "n_states": len(holder.index.graph.states),
        "recomputed": recomputed,
        "thresholds_cold": cold,
        "phase_digests": digests,
        "placement": placement,
        "timer": "outer_perf_counter_ns_through_materialization",
    }


def run_inventory_ablation() -> dict:
    design = json.loads(TRACES.read_text(encoding="utf-8"))
    traces = [t for t in design["traces"] if t["family"] == "inventory_10"]
    rows = []
    OUT.mkdir(parents=True, exist_ok=True)
    mismatches = []
    for trace in traces:
        topk = _run(trace, all_sites=False, rebuild=False)
        allsite = _run(trace, all_sites=True, rebuild=False)
        print(trace["trace_id"], "topk", topk["lifecycle_ms"], "allsite", allsite["lifecycle_ms"], flush=True)
        if topk["phase_digests"] != allsite["phase_digests"]:
            mismatches.append(trace["trace_id"])
        rows.extend([topk, allsite])
    payload = {
        "status": "OK" if not mismatches else "FAIL",
        "mismatches": mismatches,
        "note": "Supplementary. Same returned k=2 thresholds. Not pooled with the primary S=3 panel.",
        "rows": rows,
    }
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
