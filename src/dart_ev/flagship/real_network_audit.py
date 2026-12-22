"""Untimed real-network correctness audit on a preselected phase subset."""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.flagship.independent_forward import (
    enumerate_site_thresholds,
    enumerate_site_thresholds_at,
    replay_witness,
)
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG = ROOT / "configs" / "flagship" / "validation_v1" / "traces.json"
OUT = ROOT / "results" / "flagship" / "validation_v1" / "real_network_audit.json"


def _fields(trace, topo, ctx):
    issue = 900
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue)
    fields = [field0]
    for spec in trace["events"]:
        if spec is None:
            fields.append(field0)
        elif spec.get("kind") == "rush":
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", issue))
        else:
            event = {"edges": list(spec["edges"]), "on": spec["on"], "off": spec["off"], "speed": spec["speed"]}
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue, (), event))
    return fields


def audit_subset() -> dict:
    design = json.loads(CFG.read_text(encoding="utf-8"))
    traces = {t["trace_id"]: t for t in design["traces"]}
    chosen = [
        traces["val1-primary-02"],
        traces["val1-mixed-00"],
        traces["val1-noop-smoke"],
    ]
    ctx = build_context()
    records = []
    mismatches = []
    unresolved = []
    for trace in chosen:
        origins = list(trace["origins"])
        sites = int(trace.get("sites", 3))
        base, _placement = _site_topology(ctx, sites, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, origins)
        fields = _fields(trace, topo, ctx)
        footprint = OnlineFootprint(topo)
        index = OnlineIndex(footprint, fields[0], origins, 300, 5, ctx["limits"], k=2)
        maint = OnlineGraphMaintainer(footprint, fields[0], origins, 300, 5, ctx["limits"], traffic="historical")
        # Preselected phases: cold, first later field, a mid field, return-like last, and final.
        marks = sorted({0, 1, min(5, len(fields) - 1), len(fields) - 1})
        prev_sig = None
        first_effective = None
        for i, field in enumerate(fields):
            if i:
                st = index.update(field, traffic="historical", rebuild=False)
                maint.update(field, traffic="historical")
                changed = (st.get("changed_arcs") or 0) + (st.get("changed_terminals") or 0)
                if first_effective is None and changed:
                    first_effective = i
            if i not in marks and i != first_effective:
                continue
            demand = DemandDrivenBackward(maint.graph, 2)
            forward = ForwardModel(maint.graph)
            for origin, source in index.sources.items():
                idx_labs = index.index.labels(source)
                idx_thr = [lab.need_wh for lab in idx_labs]
                dem_thr = [lab.need_wh for lab in demand.labels(maint.sources[origin])]
                fwd_thr = [row["threshold_wh"] for row in forward.rank_thresholds(maint.sources[origin], 2, witnesses=False)]
                rec = {
                    "trace_id": trace["trace_id"],
                    "phase": i,
                    "origin": origin,
                    "index": idx_thr,
                    "demand": dem_thr,
                    "forward": fwd_thr,
                }
                # Independent path enumeration is feasible only on tiny graphs.
                n_states = len(maint.graph.states)
                rec["n_states"] = n_states
                if n_states <= 80:
                    site_map = enumerate_site_thresholds(maint.graph, maint.sources[origin])
                    rec["independent"] = sorted(site_map.values())[:2]
                else:
                    rec["independent"] = None
                    unresolved.append({"trace_id": trace["trace_id"], "phase": i, "reason": "graph too large for exhaustive forward enumeration", "n_states": n_states})
                if idx_thr != dem_thr or idx_thr != fwd_thr:
                    mismatches.append(rec)
                for lab in idx_labs:
                    wit = index.index.witness(source, lab.site)
                    try:
                        replay_witness(index.index.graph, source, lab.need_wh, wit["arc_ids"], lab.site)
                        rec.setdefault("witness_ok", True)
                    except ValueError as err:
                        rec["witness_ok"] = False
                        mismatches.append({**rec, "witness_error": str(err)})
                    if rec.get("independent") is not None and lab.need_wh > maint.graph.grid.reserve_wh:
                        below = enumerate_site_thresholds_at(maint.graph, source, lab.need_wh - 1)
                        if lab.site in below:
                            mismatches.append({**rec, "minimality": lab.site})
                records.append(rec)
            prev_sig = i
        _ = prev_sig
    payload = {
        "status": "PASS" if not mismatches else "FAIL",
        "n_records": len(records),
        "mismatches": mismatches,
        "unresolved_independent_enumeration": unresolved,
        "coverage": {
            "traces": [t["trace_id"] for t in chosen],
            "phases": "cold, first revision, first effective local change when observed, mid, final",
            "methods": ["index-topk", "demand-forward", "forward-search"],
            "witness_replay": True,
            "limit": "exhaustive independent enumeration only when the expanded graph has <= 80 states",
        },
        "records": records,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    report = audit_subset()
    print(json.dumps({"status": report["status"], "n": report["n_records"], "mismatches": len(report["mismatches"])}, indent=2))
