"""Real-network correctness audit with fresh graphs and independent certificates."""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.flagship.fresh_graph import compare_representations, expand_fresh, reachable_representation
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.independent_forward import replay_witness
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG = ROOT / "configs" / "flagship" / "validation_v1" / "traces.json"
OUT = ROOT / "results" / "flagship" / "validation_v2" / "real_network_audit.json"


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


def _pad(values, sites, k):
    ranks = list(values) + [None] * k
    labs = list(sites) + [None] * k
    return ranks[:k], labs[:k]


def audit_subset_v2() -> dict:
    design = json.loads(CFG.read_text(encoding="utf-8"))
    traces = {t["trace_id"]: t for t in design["traces"]}
    chosen = [
        traces["val1-primary-02"],
        traces["val1-mixed-00"],
        traces["val1-noop-smoke"],
        traces["val1-sites10-02"],
    ]
    ctx = build_context()
    records = []
    mismatches = []
    witness_ok = 0
    witness_n = 0
    finite_labels = 0
    for trace in chosen:
        origins = list(trace["origins"])
        sites_n = int(trace.get("sites", 3))
        base, _placement = _site_topology(
            ctx, sites_n, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, origins)
        fields = _fields(trace, topo, ctx)
        footprint = OnlineFootprint(topo)
        k = 2
        index = OnlineIndex(footprint, fields[0], origins, 300, 5, ctx["limits"], k=k)
        maint = OnlineGraphMaintainer(footprint, fields[0], origins, 300, 5, ctx["limits"], traffic="historical")
        marks = {0, 1, min(5, len(fields) - 1), len(fields) - 1}
        if trace["trace_id"] == "val1-mixed-00":
            marks.update({3, 4})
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
            built, fresh_rep = expand_fresh(footprint, field, origins, 300, 5, ctx["limits"])
            maintained_rep = reachable_representation(index.index.graph, index.sources)
            graph_delta = compare_representations(maintained_rep, fresh_rep)
            demand = DemandDrivenBackward(maint.graph, k)
            forward = ForwardModel(maint.graph)
            cache = ProbeCache(built["graph"])
            for origin, source in index.sources.items():
                idx_labs = index.index.labels(source)
                idx_thr = [lab.need_wh for lab in idx_labs]
                idx_sites = [lab.site for lab in idx_labs]
                ranks, site_ids = _pad(idx_thr, idx_sites, k)
                finite_labels += sum(1 for q in ranks if q is not None)
                dem_thr = [lab.need_wh for lab in demand.labels(maint.sources[origin])]
                fwd_thr = [row["threshold_wh"] for row in forward.rank_thresholds(maint.sources[origin], k, witnesses=False)]
                fresh_source = built["sources"][origin]
                cert_errors = certify_ranks(built["graph"], fresh_source, ranks, site_ids, k, cache=cache)
                rec = {
                    "trace_id": trace["trace_id"],
                    "phase": i,
                    "origin": origin,
                    "index": ranks,
                    "sites": site_ids,
                    "demand": dem_thr,
                    "forward": fwd_thr,
                    "fresh_graph_equal": not graph_delta,
                    "certificate_errors": cert_errors,
                    "n_fresh_states": fresh_rep["n_reachable"],
                    "exhaustive_enumeration": "not_attempted_graph_size",
                }
                if graph_delta:
                    mismatches.append({**rec, "graph_delta": graph_delta})
                if idx_thr != dem_thr or idx_thr != fwd_thr or cert_errors:
                    mismatches.append(rec)
                for lab in idx_labs:
                    witness_n += 1
                    wit = index.index.witness(source, lab.site)
                    try:
                        replay_witness(index.index.graph, source, lab.need_wh, wit["arc_ids"], lab.site)
                        witness_ok += 1
                    except ValueError as err:
                        mismatches.append({**rec, "witness_error": str(err)})
                records.append(rec)
    payload = {
        "status": "PASS" if not mismatches else "FAIL",
        "n_records": len(records),
        "n_finite_labels": finite_labels,
        "witness_replayed": witness_n,
        "witness_ok": witness_ok,
        "mismatches": mismatches,
        "exhaustive_enumeration_counted_as_success": False,
        "coverage": {
            "traces": [t["trace_id"] for t in chosen],
            "mixed_extra_phases": [3, 4],
            "includes_ten_site_high_change": "val1-sites10-02",
            "includes_first_and_final": True,
            "independent_certificate": "max-charge forward probes on a fresh absolute expansion",
            "limit": "city graphs are not exhaustively enumerated",
        },
        "records": records,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
