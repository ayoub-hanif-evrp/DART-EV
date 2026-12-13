"""STEP 09 static scalability pilot runner (Gate G2)."""

from __future__ import annotations

import json
import os
import random
import tracemalloc
from pathlib import Path
from time import perf_counter_ns

import yaml

from dart_ev.certified import (
    BOUND_BASELINE,
    BOUND_SITE_TIME,
    CertifiedRequest,
    SolveMode,
    build_certificate,
    check_certificate,
    solve,
)
from dart_ev.certified.timing_contract import conventional_median, ms_since
from dart_ev.incremental import Arc, Graph, Grid, Index
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.incremental.reference import full_direct


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "configs" / "cert_static_pilot_v1.yaml"


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def load_pilot_config(path=None):
    path = Path(path or DEFAULT_CONFIG)
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    cfg["_config_path"] = str(path)
    return cfg


def make_synthetic_graph(seed, *, layers_choices, width_choices, capacity_choices, reserve_max):
    rng = random.Random(seed)
    layers = rng.choice(list(layers_choices))
    width = rng.choice(list(width_choices))
    capacity = rng.choice(list(capacity_choices))
    reserve = rng.randint(0, int(reserve_max))
    states = [(f"n{loc}", t) for t in range(layers) for loc in range(width)]
    index_of = {s: i for i, s in enumerate(states)}
    arcs, aid = [], 0
    for t in range(layers - 1):
        for loc in range(width):
            for _ in range(rng.randint(1, 2)):
                tgt = (f"n{rng.randrange(width)}", t + rng.randint(1, layers - 1 - t))
                arcs.append(Arc(
                    aid, index_of[(f"n{loc}", t)], index_of[tgt],
                    tuple(rng.randint(-5, 8) for _ in range(rng.randint(1, 3))),
                ))
                aid += 1
    terminals = [
        (index_of[s], rng.randint(0, 4))
        for s in states if rng.random() < 0.3
    ]
    grid = Grid(0, layers - 1, 1, capacity, reserve)
    return Graph(grid, states, arcs, terminals)


def _rank_values(graph, source, k):
    direct = full_direct(graph)[source]
    vals = sorted(direct.values())[:k]
    while len(vals) < k:
        vals.append(None)
    return vals, direct


def oracle_validate_exact_thresholds(graph, source, k, threshold_rows):
    """Independent reference check (caller must keep outside method timers)."""
    direct = full_direct(graph)[source]
    expected = sorted(direct.values())[:k]
    while len(expected) < k:
        expected.append(None)
    got = []
    for row in threshold_rows[:k]:
        wh = row.get("threshold_wh")
        if wh is None and row.get("L") is not None and row.get("U") is not None:
            if row["L"] == row["U"]:
                wh = row["L"]
        got.append(wh)
    while len(got) < k:
        got.append(None)
    return got == expected[:k]


def _gap(lo, up):
    if lo is None or up is None:
        return None
    return up - lo


def run_index(graph, source, k):
    tracemalloc.start()
    t0 = perf_counter_ns()
    idx = Index(graph, k, all_sites=False)
    prep = _ms(t0)
    t1 = perf_counter_ns()
    labels = idx.labels(source)
    query = _ms(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
    return {
        "method": "index-topk",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        "prep_ms": prep,
        "query_ms": query,
        "checker_ms": 0.0,
        "total_ms": prep + query,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(graph.states),
        "n_movements": len(graph.arcs),
        "thresholds": rows,
        "expanded_states": len(graph.states),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_demand(graph, source, k):
    tracemalloc.start()
    t0 = perf_counter_ns()
    dem = DemandDrivenBackward(graph, k)
    prep = _ms(t0)
    t1 = perf_counter_ns()
    labels = dem.labels(source)
    query = _ms(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
    return {
        "method": "demand-driven",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        "prep_ms": prep,
        "query_ms": query,
        "checker_ms": 0.0,
        "total_ms": prep + query,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(dem.rows),
        "n_movements": sum(len(graph.outgoing[s]) for s in dem.rows),
        "thresholds": rows,
        "expanded_states": len(dem.rows),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_forward(graph, source, k):
    tracemalloc.start()
    t0 = perf_counter_ns()
    fwd = ForwardModel(graph)
    prep = _ms(t0)
    t1 = perf_counter_ns()
    ranked = fwd.rank_thresholds(source, k, witnesses=False)
    query = _ms(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows = [{"site": r["site"], "threshold_wh": r["threshold_wh"]} for r in ranked]
    return {
        "method": "forward",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        "prep_ms": prep,
        "query_ms": query,
        "checker_ms": 0.0,
        "total_ms": prep + query,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(graph.states),
        "n_movements": len(graph.arcs),
        "thresholds": rows,
        "expanded_states": len(graph.states),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_certified(graph, request, method_name):
    tracemalloc.start()
    t0 = perf_counter_ns()
    result = solve(graph, request)
    query_ms = ms_since(t0)
    t1 = perf_counter_ns()
    cert = build_certificate(graph, request, result)
    serialize_ms = ms_since(t1)
    t2 = perf_counter_ns()
    report = check_certificate(graph, cert)
    checker_ms = ms_since(t2)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    hist = result.diagnostics.get("history") or []
    first = hist[0] if hist else {}
    last = hist[-1] if hist else {}
    initial_gap = None
    final_gap = None
    if first:
        initial_gap = _gap(
            (first.get("fresh_L_ranks") or [None])[0],
            (first.get("fresh_U_ranks") or [None])[0],
        )
    if result.ranks:
        final_gap = _gap(result.ranks[0].lower, result.ranks[0].upper)
    return {
        "method": method_name,
        "status": result.status,
        "prep_ms": 0.0,
        "query_ms": query_ms,
        "cert_serialize_ms": serialize_ms,
        "checker_ms": checker_ms,
        "oracle_validation_ms": 0.0,
        "total_solver_ms": query_ms,
        "total_service_ms": query_ms + serialize_ms + checker_ms,
        "checker_accepted": report.accepted,
        "checker_errors": list(report.errors),
        "total_ms": query_ms + serialize_ms + checker_ms,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": result.expanded_states,
        "n_movements": result.generated_movements,
        "expanded_states": result.expanded_states,
        "frontier_states": result.frontier_states,
        "iterations": result.iterations,
        "stop_reason": result.stop_reason,
        "initial_gap": initial_gap,
        "final_gap": final_gap,
        "thresholds": [
            {"site": None, "threshold_wh": r.lower if r.exact else None, "L": r.lower, "U": r.upper}
            for r in result.ranks
        ],
        "bound_policy": request.bound_policy,
        "unresolved": result.status in {"UNRESOLVED", "RESOURCE_LIMIT"},
    }


def _build_request(mode_spec, k, source, capacity, reserve, max_expansions=None, policy=BOUND_BASELINE):
    mode = mode_spec["mode"]
    if mode == "exact":
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.EXACT,
            bound_policy=policy, max_expansions=max_expansions,
        )
    if mode == "tolerance":
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.TOLERANCE,
            epsilon_ticks=int(mode_spec["epsilon_ticks"]),
            bound_policy=policy, max_expansions=max_expansions,
        )
    if mode == "known_charge":
        frac = float(mode_spec.get("battery_frac", 0.5))
        span = capacity - reserve
        battery = reserve + int(round(frac * span))
        battery = min(capacity, max(reserve, battery))
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.KNOWN_CHARGE,
            starting_charge=battery, j=int(mode_spec.get("j", 1)),
            bound_policy=policy, max_expansions=max_expansions,
        )
    raise ValueError(mode)


def run_synthetic_panel(cfg):
    panel = cfg["panels"]["synthetic"]
    rows = []
    gcfg = panel["graph"]
    caps = panel.get("resource_caps", {}).get("cert_max_expansions", [None])
    for seed in panel["seeds"]:
        graph = make_synthetic_graph(
            seed,
            layers_choices=gcfg["layers"],
            width_choices=gcfg["width"],
            capacity_choices=gcfg["capacity_choices"],
            reserve_max=gcfg["reserve_max"],
        )
        n_states = len(graph.states)
        n_arcs = len(graph.arcs)
        source = int(panel["source"])
        for k in panel["k_values"]:
            R_vals, direct = _rank_values(graph, source, k)
            for mode_spec in panel["modes"]:
                if mode_spec["mode"] == "exact":
                    for method, runner in (
                        ("index-topk", run_index),
                        ("demand-driven", run_demand),
                        ("forward", run_forward),
                    ):
                        if method not in panel["methods"]:
                            continue
                        out = runner(graph, source, k)
                        t_or = perf_counter_ns()
                        oracle_ok = oracle_validate_exact_thresholds(
                            graph, source, k, out["thresholds"],
                        )
                        oracle_ms = ms_since(t_or)
                        out.update({
                            "panel": "synthetic",
                            "seed": seed,
                            "k": k,
                            "mode_id": mode_spec["id"],
                            "mode": mode_spec["mode"],
                            "n_states_ref": n_states,
                            "n_arcs_ref": n_arcs,
                            "materialized_fraction": out["n_states_materialized"] / n_states,
                            "R_star_rank1": R_vals[0],
                            "n_sites_reachable": len(direct),
                            "max_expansions": None,
                            "oracle_validation_ms": oracle_ms,
                            "validity_ok": oracle_ok,
                        })
                        rows.append(out)

                for method in panel["methods"]:
                    if not method.startswith("cert-"):
                        continue
                    policy = BOUND_SITE_TIME if method == "cert-site_time" else BOUND_BASELINE
                    for max_exp in caps:
                        req = _build_request(
                            mode_spec, k, source,
                            graph.grid.capacity_wh, graph.grid.reserve_wh,
                            max_expansions=max_exp, policy=policy,
                        )
                        out = run_certified(graph, req, method)
                        t_or = perf_counter_ns()
                        oracle_ok = True
                        if mode_spec["mode"] == "exact":
                            oracle_ok = oracle_validate_exact_thresholds(
                                graph, source, k, out["thresholds"],
                            )
                        oracle_ms = ms_since(t_or)
                        out["oracle_validation_ms"] = (
                            out.get("oracle_validation_ms", 0.0) + oracle_ms
                        )
                        out.update({
                            "panel": "synthetic",
                            "seed": seed,
                            "k": k,
                            "mode_id": mode_spec["id"],
                            "mode": mode_spec["mode"],
                            "epsilon_ticks": mode_spec.get("epsilon_ticks"),
                            "n_states_ref": n_states,
                            "n_arcs_ref": n_arcs,
                            "materialized_fraction": out["expanded_states"] / n_states,
                            "R_star_rank1": R_vals[0],
                            "n_sites_reachable": len(direct),
                            "max_expansions": max_exp,
                            "validity_ok": bool(out.get("checker_accepted", True)) and oracle_ok,
                        })
                        rows.append(out)
    return rows


def run_casablanca_panel(cfg):
    panel = cfg["panels"]["casablanca"]
    env_key = panel.get("require_env", "DART_EV_TEST_NETWORK_JSON")
    if not panel.get("enabled", True):
        return [], {"status": "disabled"}
    if not os.environ.get(env_key):
        return [], {
            "status": "SKIPPED",
            "reason": f"missing env {env_key}; no download performed",
        }
    # Environment present: still avoid large campaign — record deferred smoke note.
    return [], {
        "status": "DEFERRED",
        "reason": (
            f"{env_key} is set, but Step 09 keeps Casablanca to a future authorized "
            "smoke with explicit resource caps; synthetic panel is the G2 evidence base."
        ),
    }


def summarize(rows, casablanca_meta, cfg):
    cert_exact = [
        r for r in rows
        if r["method"].startswith("cert-") and r["mode"] == "exact" and r.get("max_expansions") is None
    ]
    index_exact = [r for r in rows if r["method"] == "index-topk" and r["mode"] == "exact"]
    demand_exact = [r for r in rows if r["method"] == "demand-driven" and r["mode"] == "exact"]

    median = conventional_median

    cert_frac = [r["materialized_fraction"] for r in cert_exact]
    index_frac = [r["materialized_fraction"] for r in index_exact]
    cert_total = [r["total_ms"] for r in cert_exact]
    index_total = [r["total_ms"] for r in index_exact]
    demand_total = [r["total_ms"] for r in demand_exact]
    checker_ms = [r["checker_ms"] for r in cert_exact]
    early_known = [
        r for r in rows
        if r["method"].startswith("cert-") and r["mode"] == "known_charge"
        and r.get("max_expansions") is None
        and r["status"] in {"CERTIFIED_FEASIBLE", "CERTIFIED_INSUFFICIENT"}
    ]
    early_tol = [
        r for r in rows
        if r["method"].startswith("cert-") and r["mode"] == "tolerance"
        and r.get("max_expansions") is None
        and r["status"] == "TOLERANCE_MET"
        and r.get("final_gap") is not None
    ]
    validity_failures = [
        r for r in rows
        if r["method"].startswith("cert-") and r.get("validity_ok") is False
    ]
    # Early stop under expansion caps: certified decisions without full graph
    capped_success = [
        r for r in rows
        if r["method"].startswith("cert-")
        and r.get("max_expansions") is not None
        and r["status"] in {
            "EXACT", "INSUFFICIENT_SITES", "TOLERANCE_MET",
            "CERTIFIED_FEASIBLE", "CERTIFIED_INSUFFICIENT",
        }
        and r["expanded_states"] < r["n_states_ref"]
    ]

    # Meaningful reduction? Compare median materialized fraction cert vs index
    med_cert_frac = median(cert_frac)
    med_index_frac = median(index_frac)
    frac_improved = (
        med_cert_frac is not None and med_index_frac is not None and med_cert_frac < med_index_frac - 1e-9
    )
    # vs demand (reachable subgraph) — often the fairer comparator for work
    demand_mat = [r["n_states_materialized"] for r in demand_exact]
    cert_mat = [r["n_states_materialized"] for r in cert_exact]
    med_cert_mat = median(cert_mat)
    med_demand_mat = median(demand_mat)
    less_than_demand = (
        med_cert_mat is not None and med_demand_mat is not None and med_cert_mat < med_demand_mat
    )

    g2 = {
        "validity_mandatory": "PASS" if not validity_failures else "FAIL",
        "n_validity_failures": len(validity_failures),
        "median_materialized_fraction_cert_exact": med_cert_frac,
        "median_materialized_fraction_index_exact": med_index_frac,
        "median_states_cert_exact": med_cert_mat,
        "median_states_demand_exact": med_demand_mat,
        "median_total_ms_cert_exact_with_checker": median(cert_total),
        "median_total_ms_index_exact": median(index_total),
        "median_total_ms_demand_exact": median(demand_total),
        "median_checker_ms_cert_exact": median(checker_ms),
        "n_known_charge_certified": len(early_known),
        "n_tolerance_met": len(early_tol),
        "n_capped_early_decisions": len(capped_success),
        "fraction_improved_vs_index": frac_improved,
        "states_below_demand_median": less_than_demand,
        "casablanca": casablanca_meta,
    }

    # Gate decision logic (honest, not forced speedup)
    if g2["validity_mandatory"] != "PASS":
        decision = "NO_GO"
        rationale = "Validity failures in checker — block further certified claims."
        redesign = "Fix checker/solver soundness before any performance work."
    elif less_than_demand or (frac_improved and median(cert_total) is not None and median(demand_total) is not None and median(cert_total) < median(demand_total)):
        decision = "GO_CONDITIONAL"
        rationale = (
            "Lazy certification shows some materialization or runtime benefit on the "
            "synthetic pilot after checker cost; proceed carefully to dynamic maintenance "
            "with continued ablation against demand-driven."
        )
        redesign = None
    elif len(early_known) + len(early_tol) + len(capped_success) > 0 and not less_than_demand:
        decision = "ITERATE"
        rationale = (
            "Exact mode often matches full reachable expansion (limited state savings vs "
            "demand-driven), but known-charge/tolerance/capped probes show early-decision "
            "value. Focus redesign on tighter envelopes / early-stop policies before a "
            "major campaign; dynamic repair (Step 10) is optional only if user accepts "
            "narrower static certified-decision scope."
        )
        redesign = (
            "Strengthen frontier bounds (site_time default trial in pilot only; Prop. F2 "
            "spatial exclusions); prioritize known-charge/tolerance service panels; avoid "
            "claiming exact-mode speedups over demand-driven without new evidence."
        )
    else:
        decision = "NO_GO_NARROW"
        rationale = (
            "No meaningful reduction in graph/movement work vs demand-driven after checker "
            "cost on this pilot; retain exact algorithm paper scope without certified-lazy "
            "performance claims."
        )
        redesign = (
            "Either improve envelopes until pilot shows clear savings, or pivot to a "
            "narrower exact / incremental-repair paper without adaptive certification claims."
        )

    g2["decision"] = decision
    g2["rationale"] = rationale
    g2["proposed_redesign"] = redesign
    g2["n_rows"] = len(rows)
    g2["config"] = cfg.get("name")
    return g2


def write_report(rows, summary, cfg, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = [
        "# Static scalability pilot (STEP 09 / Gate G2)",
        "",
        f"**Config:** `{cfg.get('name')}` (`{cfg.get('_config_path')}`)",
        f"**Decision:** `{summary['decision']}`",
        f"**Validity:** `{summary['validity_mandatory']}`",
        "",
        "## Rationale",
        "",
        summary["rationale"],
        "",
        "## Key measurements (synthetic exact mode, uncapped cert)",
        "",
        f"- Median materialized fraction cert / index: "
        f"{summary['median_materialized_fraction_cert_exact']} / "
        f"{summary['median_materialized_fraction_index_exact']}",
        f"- Median states cert / demand: "
        f"{summary['median_states_cert_exact']} / {summary['median_states_demand_exact']}",
        f"- Median total ms cert(+checker) / index / demand: "
        f"{summary['median_total_ms_cert_exact_with_checker']} / "
        f"{summary['median_total_ms_index_exact']} / "
        f"{summary['median_total_ms_demand_exact']}",
        f"- Median checker ms: {summary['median_checker_ms_cert_exact']}",
        f"- Known-charge certified rows: {summary['n_known_charge_certified']}",
        f"- Tolerance-met rows: {summary['n_tolerance_met']}",
        f"- Capped early decisions: {summary['n_capped_early_decisions']}",
        f"- Rows: {summary['n_rows']}",
        "",
        "## Casablanca panel",
        "",
        f"- Status: `{summary['casablanca'].get('status')}`",
        f"- Detail: {summary['casablanca'].get('reason', summary['casablanca'])}",
        "",
        "## Proposed redesign" if summary.get("proposed_redesign") else "## Proposed redesign",
        "",
        summary.get("proposed_redesign") or "_None — continue planned path under GO_CONDITIONAL._",
        "",
        "## Note",
        "",
        "All instances preserved in `rows.json`, including slower-than-baseline runs.",
    ]
    (out_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_dir / "REPORT.md"


def write_g2_decision(summary, cfg):
    path = ROOT / "docs" / "research_v2" / "G2_DECISION.md"
    text = f"""# Gate G2 decision (STEP 09)

**Pilot:** `{cfg.get('name')}`  
**Decision:** `{summary['decision']}`  
**Validity:** `{summary['validity_mandatory']}`

## Supporting measurements

| Metric | Value |
|---|---|
| Median cert materialized fraction (exact, uncapped) | {summary['median_materialized_fraction_cert_exact']} |
| Median index materialized fraction | {summary['median_materialized_fraction_index_exact']} |
| Median cert states / demand states | {summary['median_states_cert_exact']} / {summary['median_states_demand_exact']} |
| Median total ms cert(+checker) / index / demand | {summary['median_total_ms_cert_exact_with_checker']} / {summary['median_total_ms_index_exact']} / {summary['median_total_ms_demand_exact']} |
| Median checker ms | {summary['median_checker_ms_cert_exact']} |
| Known-charge certified | {summary['n_known_charge_certified']} |
| Tolerance met | {summary['n_tolerance_met']} |
| Capped early decisions | {summary['n_capped_early_decisions']} |
| Validity failures | {summary['n_validity_failures']} |
| Casablanca panel | {summary['casablanca'].get('status')} |

## Rationale

{summary['rationale']}

## Redesign proposal

{summary.get('proposed_redesign') or '_None._'}

## User choice (next)

Per master prompt: the user decides whether to iterate Step 07/09, pivot, or retain a narrower exact algorithm paper. Step 10 (dynamic maintenance) should not proceed as a performance claim if this gate is `NO_GO` / `NO_GO_NARROW` without an explicit user override.
"""
    path.write_text(text, encoding="utf-8")
    return path


def run_pilot(config_path=None):
    cfg = load_pilot_config(config_path)
    rows = []
    if cfg["panels"]["synthetic"].get("enabled", True):
        rows.extend(run_synthetic_panel(cfg))
    casa_rows, casa_meta = run_casablanca_panel(cfg)
    rows.extend(casa_rows)
    summary = summarize(rows, casa_meta, cfg)
    out_dir = ROOT / "results" / "v2" / "static_pilot"
    write_report(rows, summary, cfg, out_dir)
    write_g2_decision(summary, cfg)
    return {"rows": rows, "summary": summary, "out_dir": str(out_dir)}
