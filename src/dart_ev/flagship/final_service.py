"""v2 service certificates and bounded ten-site sensitivity.

The case list is frozen before any certificate replay. Fresh graphs are built
from the requested absolute field. A threshold-only cache hit is never treated
as a live witness from the previously materialized solver state.
"""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.flagship.direct_cache import SourceLRU
from dart_ev.flagship.fresh_graph import compare_representations, expand_fresh, reachable_representation
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.independent_forward import replay_witness
from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.flagship.validation_v2 import (
    BUDGET,
    CACHE_ENTRIES,
    CFG_DIR,
    K,
    STEP,
    fields_for_trace,
)
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.fair_campaign import topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_OUT = ROOT / "configs" / "flagship" / "final_audit"
OUT_ROOT = ROOT / "results" / "flagship" / "final_audit"
SELECTED_BLOCKS = ["val2-b00", "val2-b01", "val2-b02", "val2-b04", "val2-b06"]
PLACEMENT_SEED_INDEX = 0


def _traces():
    design = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    return design["traces"]


def _event_kind(spec):
    if spec is None:
        return "normal"
    if spec.get("kind") == "rush":
        return "rush"
    return "local"


def _first_effective_phase(trace, ctx):
    origins = list(trace["origins"])
    base, _ = _site_topology(ctx, int(trace.get("sites", 3)), ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, origins)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    maint = OnlineGraphMaintainer(footprint, field0, origins, BUDGET, STEP, ctx["limits"], traffic="historical")
    for i, field in enumerate(fields, start=1):
        st = maint.update(field, traffic="historical")
        changed = (st.get("changed_arcs") or 0) + (st.get("changed_terminals") or 0) + (st.get("added_states") or 0)
        if changed:
            return i
    return None


def _mixed_marks(trace, ctx):
    origins = list(trace["origins"])
    base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, origins)
    field0, fields = fields_for_trace(trace, topo, ctx)
    static = static_model_fingerprint(topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])

    def key_of(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins, budget=BUDGET, step=STEP, k=K)

    keys = [key_of(field0)] + [key_of(field) for field in fields]
    kinds = ["cold"] + [_event_kind(spec) for spec in trace["events"]]
    first_rush = next(i for i, kind in enumerate(kinds) if kind == "rush")
    normal_return = next(i for i in range(first_rush + 1, len(kinds)) if kinds[i] == "normal")
    seen = {keys[0]}
    repeated_rush_hit = None
    next_fresh_miss = None
    for i in range(1, len(keys)):
        if kinds[i] == "rush" and keys[i] in seen and repeated_rush_hit is None and i != first_rush:
            repeated_rush_hit = i
        if repeated_rush_hit is not None and next_fresh_miss is None and keys[i] not in seen:
            next_fresh_miss = i
        seen.add(keys[i])
    cache = SourceLRU(CACHE_ENTRIES)
    cache.store(keys[0], {o: [0] for o in origins})
    seen_req = {keys[0]}
    eviction_then_miss = None
    evicted = False
    for i in range(1, len(keys)):
        before = cache.evictions
        hit = cache.peek_all(keys[i], origins) is not None
        if not hit:
            if evicted and keys[i] not in seen_req:
                eviction_then_miss = i
                break
            cache.store(keys[i], {o: [0] for o in origins})
            if cache.evictions > before:
                evicted = True
        seen_req.add(keys[i])
    return {
        "first_rush": first_rush,
        "normal_return": normal_return,
        "repeated_rush_hit": repeated_rush_hit,
        "next_fresh_miss": next_fresh_miss,
        "eviction_then_miss": eviction_then_miss,
        "n_unique_keys": len(set(keys)),
    }


def freeze_service_cases():
    path = CFG_OUT / "service_cases.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    ctx = build_context()
    traces = _traces()
    by_id = {t["trace_id"]: t for t in traces}
    cases = []
    roads = set()
    for block in SELECTED_BLOCKS:
        for family in ("local_low", "local_high", "mixed"):
            trace = by_id[f"{block}-{family}"]
            roads.add(trace["road"])
            phases = {0: "cold", len(trace["events"]): "final"}
            first = _first_effective_phase(trace, ctx)
            if first is not None:
                phases[first] = "first_effective_edit"
            extra = {}
            if family == "mixed":
                extra = _mixed_marks(trace, ctx)
                for name in ("first_rush", "normal_return", "repeated_rush_hit", "next_fresh_miss", "eviction_then_miss"):
                    if extra.get(name) is not None:
                        phases[extra[name]] = name
            cases.append({
                "case_id": f"{trace['trace_id']}",
                "block_id": block,
                "trace_id": trace["trace_id"],
                "family": family,
                "road": trace["road"],
                "origins": list(trace["origins"]),
                "expected_origin_count": len(trace["origins"]),
                "sites": 3,
                "phases": [{"phase": p, "role": phases[p]} for p in sorted(phases)],
                "mixed_marks": extra or None,
            })
    ten = []
    for block in SELECTED_BLOCKS:
        for family in ("local_low", "local_high", "mixed"):
            trace = by_id[f"{block}-{family}"]
            ten.append({
                "case_id": f"{trace['trace_id']}-sites10",
                "block_id": block,
                "trace_id": trace["trace_id"],
                "family": family,
                "sites": 10,
                "hypothetical_additions": 7,
                "phases": [0, len(trace["events"])],
                "expected_origin_count": len(trace["origins"]),
            })
    expected_records = sum(c["expected_origin_count"] * len(c["phases"]) for c in cases)
    payload = {
        "status": "frozen",
        "frozen_before_replay": True,
        "selected_blocks": SELECTED_BLOCKS,
        "roads": sorted(roads),
        "placement_seed": ctx["protocol"]["hypothetical_sites"]["placement_seeds"][PLACEMENT_SEED_INDEX],
        "primary_sites": 3,
        "cases": cases,
        "ten_site_cases": ten,
        "expected_primary_origin_phases": expected_records,
        "expected_ten_site_origin_phases": sum(c["expected_origin_count"] * len(c["phases"]) for c in ten),
        "note": "Phase IDs and expected origin counts were fixed before certificate replay.",
    }
    if len(roads) != 4:
        raise RuntimeError(f"selected blocks do not cover four roads: {sorted(roads)}")
    write_lf_json(path, payload)
    write_lf_json(OUT_ROOT / "service_cases_freeze.json", payload)
    return payload


def _pad(values, sites, k):
    ranks = list(values) + [None] * k
    labs = list(sites) + [None] * k
    return ranks[:k], labs[:k]


def _replay_cached(trace, ctx, phases):
    origins = list(trace["origins"])
    base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, origins)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    static = static_model_fingerprint(topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
    index = OnlineIndex(footprint, field0, origins, BUDGET, STEP, ctx["limits"], k=K)
    cache = SourceLRU(CACHE_ENTRIES)

    def key_of(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins, budget=BUDGET, step=STEP, k=K)

    cold = {o: _pad([lab.need_wh for lab in index.index.labels(s)], [], K)[0] for o, s in index.sources.items()}
    cache.store(key_of(field0), cold)
    snapshots = {0: {
        "hit": False,
        "hit_vector": {o: False for o in origins},
        "materialized": True,
        "answers": {o: _pad(cold[o], [], K)[0] for o in origins},
        "sites": {o: [lab.site for lab in index.index.labels(index.sources[o])] for o in origins},
        "field": field0,
        "live_index": True,
        "representation": reachable_representation(index.index.graph, index.sources),
    }}
    wanted = set(phases)
    for i, field in enumerate(fields, start=1):
        key = key_of(field)
        peeked = cache.peek_all(key, origins)
        hit_vector = {o: peeked is not None for o in origins}
        if peeked is not None:
            answers = {o: _pad(peeked[o], [], K)[0] for o in origins}
            sites = {o: [None] * K for o in origins}
            materialized = False
        else:
            index.update(field, traffic="historical", rebuild=False)
            answers = {}
            sites = {}
            for o, s in index.sources.items():
                labs = index.index.labels(s)
                answers[o] = _pad([lab.need_wh for lab in labs], [], K)[0]
                sites[o] = _pad([], [lab.site for lab in labs], K)[1]
            cache.store(key, answers)
            materialized = True
        if i in wanted:
            snapshots[i] = {
                "hit": peeked is not None,
                "hit_vector": hit_vector,
                "materialized": materialized,
                "answers": answers,
                "sites": sites,
                "field": field,
                "live_index": materialized,
                "representation": reachable_representation(index.index.graph, index.sources) if materialized else None,
            }
    return footprint, topo, index, snapshots


def run_service_audit():
    frozen = freeze_service_cases()
    ctx = build_context()
    traces = {t["trace_id"]: t for t in _traces()}
    records = []
    mismatches = []
    witness_ok = 0
    witness_n = 0
    finite_ranks = 0
    unanswered = 0
    for case in frozen["cases"]:
        trace = traces[case["trace_id"]]
        phase_ids = [p["phase"] for p in case["phases"]]
        footprint, topo, index, snapshots = _replay_cached(trace, ctx, phase_ids)
        if len(trace["origins"]) != case["expected_origin_count"]:
            mismatches.append({"case_id": case["case_id"], "error": "origin count"})
        for phase in case["phases"]:
            snap = snapshots[phase["phase"]]
            # Check the returned cache-hit vector before materialization claims.
            if snap["hit"] and snap["materialized"]:
                mismatches.append({"case_id": case["case_id"], "phase": phase["phase"], "error": "hit marked materialized"})
            if (not snap["hit"]) and phase["phase"] != 0 and not snap["materialized"]:
                mismatches.append({"case_id": case["case_id"], "phase": phase["phase"], "error": "miss not materialized"})
            built, fresh_rep = expand_fresh(footprint, snap["field"], trace["origins"], BUDGET, STEP, ctx["limits"])
            cache = ProbeCache(built["graph"])
            graph_delta = None
            if snap["live_index"]:
                graph_delta = compare_representations(snap["representation"], fresh_rep)
            for origin in trace["origins"]:
                ranks = list(snap["answers"][origin])
                sites = list(snap["sites"][origin])
                if snap["hit"]:
                    # Threshold-only hit: recover site identities from a fresh index query
                    # solely to name retained sites; do not claim a live witness.
                    fresh_index = OnlineIndex(footprint, snap["field"], trace["origins"], BUDGET, STEP, ctx["limits"], k=K)
                    labs = fresh_index.index.labels(fresh_index.sources[origin])
                    sites = _pad([], [lab.site for lab in labs], K)[1]
                    fresh_ranks = _pad([lab.need_wh for lab in labs], [], K)[0]
                    if fresh_ranks != ranks:
                        mismatches.append({
                            "case_id": case["case_id"], "phase": phase["phase"], "origin": origin,
                            "error": "cached thresholds disagree with fresh requested field",
                            "cached": ranks, "fresh": fresh_ranks,
                        })
                finite_ranks += sum(1 for q in ranks if q is not None)
                unanswered += sum(1 for q in ranks if q is None)
                source = built["sources"][origin]
                cert_errors = certify_ranks(built["graph"], source, ranks, sites, K, cache=cache)
                rec = {
                    "case_id": case["case_id"],
                    "trace_id": trace["trace_id"],
                    "phase": phase["phase"],
                    "role": phase["role"],
                    "origin": origin,
                    "cache_hit": snap["hit"],
                    "hit_vector": snap["hit_vector"],
                    "materialized": snap["materialized"],
                    "ranks": ranks,
                    "sites": sites,
                    "certificate_errors": cert_errors,
                    "fresh_graph_equal": None if graph_delta is None else (not graph_delta),
                    "live_witness_claimed": bool(snap["live_index"] and not snap["hit"]),
                    "exhaustive_enumeration": "not_attempted",
                }
                if graph_delta:
                    mismatches.append({**rec, "graph_delta": graph_delta})
                if cert_errors:
                    mismatches.append(rec)
                if snap["live_index"] and not snap["hit"]:
                    labs = index.index.labels(index.sources[origin])
                    for lab in labs:
                        witness_n += 1
                        wit = index.index.witness(index.sources[origin], lab.site)
                        try:
                            replay_witness(index.index.graph, index.sources[origin], lab.need_wh, wit["arc_ids"], lab.site)
                            witness_ok += 1
                        except ValueError as err:
                            mismatches.append({**rec, "witness_error": str(err)})
                elif snap["hit"]:
                    rec["witness_note"] = "threshold-only hit; live witness not claimed"
                records.append(rec)
    expected = frozen["expected_primary_origin_phases"]
    if len(records) != expected:
        mismatches.append({"error": f"origin-phase coverage {len(records)} != {expected}"})
    payload = {
        "status": "PASS" if not mismatches else "FAIL",
        "n_records": len(records),
        "expected_records": expected,
        "n_finite_ranks": finite_ranks,
        "n_unanswered_ranks": unanswered,
        "witness_replayed": witness_n,
        "witness_ok": witness_ok,
        "mismatches": mismatches,
        "exhaustive_enumeration_counted_as_success": False,
        "cases": [c["case_id"] for c in frozen["cases"]],
        "records": records,
    }
    write_lf_json(OUT_ROOT / "v2_service_audit.json", payload)
    if mismatches:
        write_lf_json(OUT_ROOT / "v2_service_counterexample.json", {"mismatches": mismatches[:8]})
    return payload


def _reachable_site_count(graph, source, cache):
    capacity = int(graph.grid.capacity_wh)
    return len(cache.sites_at(source, capacity))


def run_ten_site_sensitivity():
    frozen = freeze_service_cases()
    ctx = build_context()
    traces = {t["trace_id"]: t for t in _traces()}
    seed = frozen["placement_seed"]
    rows = []
    mismatches = []
    for case in frozen["ten_site_cases"]:
        trace = traces[case["trace_id"]]
        origins = list(trace["origins"])
        for sites_n, label in ((3, "curated_three"), (10, "ten_including_seven_hypothetical")):
            base, placement = _site_topology(ctx, sites_n, seed)
            topo = topology_with_origins(base, origins)
            footprint = OnlineFootprint(topo)
            field0, fields = fields_for_trace(trace, topo, ctx)
            phase_fields = {0: field0, len(fields): fields[-1]}
            index = OnlineIndex(footprint, field0, origins, BUDGET, STEP, ctx["limits"], k=K)
            all_index = OnlineIndex(footprint, field0, origins, BUDGET, STEP, ctx["limits"], k=sites_n)
            current = 0
            for phase in case["phases"]:
                while current < phase:
                    current += 1
                    field = fields[current - 1]
                    index.update(field, traffic="historical", rebuild=False)
                    all_index.update(field, traffic="historical", rebuild=False)
                field = phase_fields[phase]
                built, fresh_rep = expand_fresh(footprint, field, origins, BUDGET, STEP, ctx["limits"])
                cache = ProbeCache(built["graph"])
                for origin, source in index.sources.items():
                    labs = index.index.labels(source)
                    ranks, site_ids = _pad([lab.need_wh for lab in labs], [lab.site for lab in labs], K)
                    all_labs = all_index.index.labels(all_index.sources[origin])
                    all_ranks = [lab.need_wh for lab in all_labs]
                    cert_errors = certify_ranks(built["graph"], built["sources"][origin], ranks, site_ids, K, cache=cache)
                    n_reach = _reachable_site_count(built["graph"], built["sources"][origin], cache)
                    topk_matches_allsite = ranks == (all_ranks[:K] + [None] * K)[:K]
                    rec = {
                        "case_id": case["case_id"],
                        "inventory": label,
                        "sites": sites_n,
                        "hypothetical": sites_n > 3,
                        "phase": phase,
                        "origin": origin,
                        "ranks": ranks,
                        "rank2_finite": ranks[1] is not None,
                        "reachable_sites": n_reach,
                        "more_than_two_reachable": n_reach > 2,
                        "all_site_ranks": all_ranks,
                        "topk_matches_allsite_prefix": topk_matches_allsite,
                        "certificate_errors": cert_errors,
                        "placement": placement,
                        "n_fresh_states": fresh_rep["n_reachable"],
                    }
                    if cert_errors or not topk_matches_allsite:
                        mismatches.append(rec)
                    rows.append(rec)
    def summarize(inventory, phase):
        sub = [r for r in rows if r["inventory"] == inventory and r["phase"] == phase]
        n = len(sub)
        return {
            "n_origin_phases": n,
            "rank2_finite": sum(1 for r in sub if r["rank2_finite"]),
            "rank2_unavailable": sum(1 for r in sub if not r["rank2_finite"]),
            "reachable_ge_2": sum(1 for r in sub if r["reachable_sites"] >= 2),
            "reachable_gt_2": sum(1 for r in sub if r["more_than_two_reachable"]),
            "reachable_zero": sum(1 for r in sub if r["reachable_sites"] == 0),
            "fraction_rank2_finite": (sum(1 for r in sub if r["rank2_finite"]) / n) if n else None,
            "fraction_more_than_two_reachable": (sum(1 for r in sub if r["more_than_two_reachable"]) / n) if n else None,
        }
    payload = {
        "status": "PASS" if not mismatches else "FAIL",
        "timed": False,
        "placement_seed": seed,
        "n_rows": len(rows),
        "expected_rows": frozen["expected_ten_site_origin_phases"] * 2,
        "mismatches": mismatches,
        "summary": {
            "three_cold": summarize("curated_three", 0),
            "three_final": summarize("curated_three", 100),
            "ten_cold": summarize("ten_including_seven_hypothetical", 0),
            "ten_final": summarize("ten_including_seven_hypothetical", 100),
        },
        "rows": rows,
        "note": "Untimed sensitivity. Seven added sites are hypothetical. Label counts are not runtime or RAM claims.",
    }
    if payload["n_rows"] != payload["expected_rows"]:
        payload["status"] = "FAIL"
        payload["mismatches"] = list(mismatches) + [{"error": "ten-site coverage"}]
    write_lf_json(OUT_ROOT / "ten_site_sensitivity.json", payload)
    return payload


def replay_b00_timeline():
    """Deterministic untimed request timeline for the B00 mixed worked example."""
    ctx = build_context()
    trace = next(t for t in _traces() if t["trace_id"] == "val2-b00-mixed")
    origins = list(trace["origins"])
    base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, origins)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    static = static_model_fingerprint(topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
    index = OnlineIndex(footprint, field0, origins, BUDGET, STEP, ctx["limits"], k=K)
    cache = SourceLRU(CACHE_ENTRIES)

    def key_of(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins, budget=BUDGET, step=STEP, k=K)

    def answers():
        return {o: _pad([lab.need_wh for lab in index.index.labels(s)], [], K)[0] for o, s in index.sources.items()}

    cold = answers()
    cold_key = key_of(field0)
    cache.store(cold_key, cold)
    rows = [{
        "revision": 0,
        "requested": "cold",
        "cache": "cold_store",
        "materialized": "cold",
        "answer_changed": False,
    }]
    prev = cold
    materialized = "cold"
    seen = {cold_key: "cold"}
    for i, (spec, field) in enumerate(zip(trace["events"], fields), start=1):
        key = key_of(field)
        kind = _event_kind(spec)
        label = seen.get(key, f"{kind}-{len(seen)}")
        seen.setdefault(key, label)
        hit = cache.peek_all(key, origins) is not None
        if hit:
            current = cache.peek_all(key, origins)
            cache_state = "hit"
        else:
            index.update(field, traffic="historical", rebuild=False)
            current = answers()
            cache.store(key, current)
            materialized = label
            cache_state = "miss"
        rows.append({
            "revision": i,
            "requested": label,
            "requested_kind": kind,
            "cache": cache_state,
            "materialized": materialized,
            "answer_changed": current != prev,
        })
        prev = current
    payload = {
        "trace_id": trace["trace_id"],
        "timed": False,
        "note": "Worked example replayed from the frozen B00 mixed schedule. Not a timing measurement.",
        "rows": rows,
    }
    write_lf_json(OUT_ROOT / "b00_mixed_timeline.json", payload)
    return payload


def replay_rank_coverage(run_id: str = "run_corrected_timing"):
    """Untimed per-origin rank coverage on the frozen three-site traces."""
    ctx = build_context()
    traces = _traces()
    rows = []
    for trace in traces:
        origins = list(trace["origins"])
        base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, origins)
        footprint = OnlineFootprint(topo)
        field0, fields = fields_for_trace(trace, topo, ctx)
        index = OnlineIndex(footprint, field0, origins, BUDGET, STEP, ctx["limits"], k=K)
        demand_graph = OnlineGraphMaintainer(footprint, field0, origins, BUDGET, STEP, ctx["limits"], traffic="historical")
        phases = [0] + list(range(1, len(fields) + 1))
        current_fields = [field0] + list(fields)
        for phase in phases:
            if phase:
                field = fields[phase - 1]
                index.update(field, traffic="historical", rebuild=False)
                demand_graph.update(field, traffic="historical")
            built, _ = expand_fresh(footprint, current_fields[phase], origins, BUDGET, STEP, ctx["limits"])
            cache = ProbeCache(built["graph"])
            demand = DemandDrivenBackward(demand_graph.graph, K)
            for origin, source in index.sources.items():
                labs = index.index.labels(source)
                ranks, sites = _pad([lab.need_wh for lab in labs], [lab.site for lab in labs], K)
                dem = [lab.need_wh for lab in demand.labels(demand_graph.sources[origin])]
                n_reach = len(cache.sites_at(built["sources"][origin], int(built["graph"].grid.capacity_wh)))
                rows.append({
                    "trace_id": trace["trace_id"],
                    "block_id": trace["block_id"],
                    "family": trace["family"],
                    "phase": phase,
                    "origin": origin,
                    "rank1_finite": ranks[0] is not None,
                    "rank2_finite": ranks[1] is not None,
                    "thresholds": ranks,
                    "sites": sites,
                    "distinct_sites_returned": sum(1 for s in sites if s is not None),
                    "reachable_sites": n_reach,
                    "demand_thresholds": dem,
                    "agree": ranks == _pad(dem, [], K)[0],
                })
    payload = {
        "status": "PASS" if all(r["agree"] for r in rows) else "FAIL",
        "timed": False,
        "run_id": run_id,
        "n_origin_phases": len(rows),
        "cold_block_origin": None,
        "rows": rows,
    }
    # Cold start counted once per block, not once per family.
    cold = []
    seen = set()
    for trace in traces:
        if trace["block_id"] in seen:
            continue
        seen.add(trace["block_id"])
        cold.extend([r for r in rows if r["trace_id"] == trace["trace_id"] and r["phase"] == 0])
    payload["cold_block_origin"] = {
        "n": len(cold),
        "rank1_finite": sum(1 for r in cold if r["rank1_finite"]),
        "rank2_finite": sum(1 for r in cold if r["rank2_finite"]),
        "note": "Each block counted once. These are not 32 distinct origins.",
    }
    write_lf_json(OUT_ROOT / run_id / "rank_coverage.json", payload)
    return payload
