"""Decisive final panel (configs/decisive_manifest.json, frozen pre-run).

Part 1: shared-query forecast-revision workload for the index methods
(repair / work-budgeted adaptive repair / full rebuild) on rotating origin
pairs.  Part 2: origin-count scaling of the threshold contract for the index
versus the strong forward exact comparator and the demand-driven backward
comparator on one frozen sequence.  Part 3: static and refreshed route-menu
threshold gaps and coverage on the same sequence.

All methods see the same fields, graph and query contracts.  Field and
discovery work is shared infrastructure for the index methods and is
recorded separately from solver service.  Held-out physical cohorts are not
used: recent-observation inputs come from archived tuning-draw controls.

Unit boundary (review step 2): quantities recorded by this module are in
internal 0.1 Wh solver ticks despite their ``*_wh`` names; the deposited
files are immutable originals.  Physical Wh exports are produced only by
scripts/migrate_decisive_units.py through dart_ev.incremental.units and
checked by dart_ev.realism.unit_audit.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from dart_ev.incremental.adaptive import apply_adaptive
from dart_ev.incremental.schema import digest, read, write
from dart_ev.realism.release_benchmark import signature
from dart_ev.realism.models import Field
from dart_ev.realism.release_study import inputs, prepared
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, millis
from dart_ev.incremental.forward_search import (
    DemandDrivenBackward,
    ForwardModel,
    menu_site_paths,
    menu_thresholds,
    path_threshold,
    replay_arcs,
)


def _capture_keyed_paths(graph, source, menu):
    """Convert arc-ID paths to (arc, source key, target key) triples.

    State keys stay stable across OnlineGraph revisions, so a menu captured
    on an earlier graph can be re-priced later; a missing or rewired arc
    makes that menu path infeasible under the new forecast.

    HISTORICAL (review step 5): this timed-identity repricing is flawed -
    a travel-time revision that lands the same physical movement on a
    different time layer discards a still-legal physical route.  Retained
    only to reproduce the archived part-3 deposit; the corrected
    comparator is dart_ev.realism.menu_replay (configs/menu_protocol.yaml).
    """
    keyed = {}
    for site, paths in menu.items():
        converted = []
        for arc_ids in paths:
            state, steps = source, []
            for arc_id in arc_ids:
                arc = graph.outgoing[state][arc_id].arc
                steps.append((arc_id, graph.states[state], graph.states[arc.target]))
                state = arc.target
            converted.append(steps)
        keyed[site] = converted
    return keyed


def _price_keyed_paths(active, origin_edge, keyed):
    graph = active.index.graph
    source = active.sources[origin_edge]
    priced = {}
    for site, paths in keyed.items():
        best = None
        for steps in paths:
            arc_ids, feasible = [], True
            for arc_id, source_key, target_key in steps:
                state = active.ids.get(source_key)
                movement = graph.outgoing[state].get(arc_id) if state is not None else None
                if movement is None or graph.states[movement.arc.target] != target_key:
                    feasible = False
                    break
                arc_ids.append(arc_id)
            if not feasible:
                continue
            need, _ = path_threshold(graph, source, arc_ids)
            if need is not None and (best is None or need < best):
                best = need
        if best is not None:
            priced[site] = best
    return priced

ROOT = Path(".")
MANIFEST = ROOT / "configs/decisive_manifest.json"
ROWS_PATH = ROOT / "results/source/decisive_rows.json"
SUMMARY_PATH = ROOT / "results/source/decisive_summary.json"
BUDGET, STEP, K = 300, 5, 2
ADAPTIVE_BUDGET = 5000
REPEATS = 3
BATTERY_FRACTIONS = (0.06, 0.08, 0.10, 0.15, 0.20)
METHODS = ("index-repair", "index-adaptive", "full-rebuild")
PAIRS = ((0, 1), (2, 3), (4, 5), (6, 7), (1, 2), (3, 4), (5, 6), (7, 0))


def _make_factory(inp):
    _, _, _, topology, _, _ = inp
    fit, config, vehicle = prepared(inp)

    def make(condition, issue, data=(), disruption=None):
        return Field(topology, config, vehicle, fit, data, condition, issue, disruption)

    return make


def _phases(inp, draw, make):
    _, _, archive, topology, _, _ = inp
    condition = "rush_hour" if draw % 2 else "normal"
    issue = (900, 1500)[draw % 2]
    corridor = topology["corridors"]["U1" if (draw // 2) % 2 == 0 else "U2"]
    event = corridor | {"on": issue + 15, "off": issue + BUDGET - 15}
    observations = read(archive / f"tune/control/tune-0{draw % 4 + 1}-R/movements.json")["movements"]
    base = make(condition, issue)
    restricted = make(condition, issue, (), event)
    recent_field = make(condition, issue, observations)
    return [
        ("restriction", "historical", restricted),
        ("reopening", "historical", base),
        ("recent observations", "recent", recent_field),
        ("empty control", "recent", recent_field),
    ], base


def _run_part1_method(inp, release, draw, repeat, method, footprint, origins, phases, base):
    """One (sequence, repeat, method) part-1 run; shared by the in-process
    panel and the fresh-process replication (decisive_fresh)."""
    active = OnlineIndex(footprint, base, origins, BUDGET, STEP, release["limits"], k=K)
    build_row = dict(active.build)
    rows = []
    for phase, traffic, field in phases:
        started = perf_counter_ns()
        if method == "index-adaptive":
            # Compose the budgeted repair without editing the frozen
            # OnlineIndex: shadow Index.apply for this call only.
            adaptive_info = {}
            index = active.index

            def _apply(batch, *, rebuild=False, diagnostics=True, _index=index):
                stats, info = apply_adaptive(
                    _index, batch, ADAPTIVE_BUDGET, diagnostics=diagnostics)
                adaptive_info.update(info)
                return stats

            index.apply = _apply
            try:
                measurements = active.update(field, traffic=traffic, rebuild=False)
            finally:
                del index.apply
            measurements["adaptive"] = dict(adaptive_info)
        else:
            measurements = active.update(
                field, traffic=traffic, rebuild=method == "full-rebuild")
        query_started = perf_counter_ns()
        answers = active.query()
        query_ms = millis(query_started)
        elapsed = millis(started)
        # Independent witness replay for the first labelled origin.
        replay_ok = None
        graph = active.index.graph
        for edge, state in active.sources.items():
            labels = active.index.labels(state)
            if labels:
                witness = active.index.witness(state, labels[0].site)
                replay = replay_arcs(graph, state, labels[0].need_wh, witness["arc_ids"])
                replay_ok = labels[0].site in graph.terminals[replay["terminal_state"]]
                break
        rows.append({
            "sequence": draw, "repeat": repeat, "method": method, "phase": phase,
            "build": build_row, "update": measurements, "query_ms": query_ms,
            "solver_service_ms": measurements["index_ms"] + query_ms,
            "pipeline_ms": elapsed, "answers_sha256": digest(answers),
            "rows_signature": signature(active.index), "witness_replay_ok": replay_ok,
            "origins": origins,
        })
    del active
    return rows


def _run_part1_sequence(inp, release, draw):
    _, _, _, topology, _, _ = inp
    footprint = OnlineFootprint(topology)
    origins = [topology["origins"][i] for i in PAIRS[draw]]
    phases, base = _phases(inp, draw, _make_factory(inp))
    rows = []
    for repeat in range(REPEATS):
        order = [METHODS[(repeat + draw + j) % len(METHODS)] for j in range(len(METHODS))]
        for method in order:
            rows += _run_part1_method(inp, release, draw, repeat, method,
                                      footprint, origins, phases, base)
    return rows


def _run_part2_and_3(inp, release):
    _, _, _, topology, _, _ = inp
    footprint = OnlineFootprint(topology)
    shot = sorted(topology["origins"], key=lambda p: (footprint.optimistic[p], p))
    nested = [shot[:1], shot[:4], shot[:8]]
    draw = 0
    condition, issue = "normal", 900
    corridor = topology["corridors"]["U1"]
    event = corridor | {"on": issue + 15, "off": issue + BUDGET - 15}
    make = _make_factory(inp)
    fields = [
        ("initial", "historical", make(condition, issue)),
        ("restriction", "historical", make(condition, issue, (), event)),
    ]
    active = OnlineIndex(footprint, fields[0][2], shot, BUDGET, STEP, release["limits"], k=K)
    graph_build = dict(active.build)
    part2, part3 = [], []
    static_menu = {}
    for phase_index, (phase, traffic, field) in enumerate(fields):
        if phase_index:
            update_stats = active.update(field, traffic=traffic, rebuild=False)
        else:
            update_stats = None
        graph = active.index.graph
        capacity = graph.grid.capacity_wh
        batteries = [round(fraction * capacity) for fraction in BATTERY_FRACTIONS]

        started = perf_counter_ns()
        model = ForwardModel(graph)
        model_ms = millis(started)
        demand = DemandDrivenBackward(graph, K)

        per_origin = []
        for origin_edge in shot:
            source = active.sources[origin_edge]
            started = perf_counter_ns()
            index_reply = active.index.query(source, capacity)
            index_ms = millis(started)

            started = perf_counter_ns()
            ranked = model.rank_thresholds(source, K)
            forward_threshold_ms = millis(started)
            started = perf_counter_ns()
            known = [model.known_charge(source, b, K) for b in batteries]
            forward_known_ms = millis(started)

            started = perf_counter_ns()
            demand_labels = demand.labels(source)
            demand_ms = millis(started)

            index_values = [label.need_wh for label in active.index.labels(source)]
            forward_values = [row["threshold_wh"] for row in ranked]
            if index_values != forward_values:
                raise ValueError(f"forward/index threshold mismatch in {phase} for {origin_edge}")
            if [label.need_wh for label in demand_labels] != index_values:
                raise ValueError(f"demand-driven/index threshold mismatch in {phase} for {origin_edge}")
            for row in ranked:
                replay = replay_arcs(graph, source, row["threshold_wh"], row["witness"]["arc_ids"])
                if row["site"] not in graph.terminals[replay["terminal_state"]]:
                    raise ValueError("forward witness replay failed")
            per_origin.append({
                "origin": origin_edge, "index_query_ms": index_ms,
                "forward_threshold_ms": forward_threshold_ms, "forward_known_ms": forward_known_ms,
                "demand_ms": demand_ms, "thresholds_wh": forward_values,
                "site_thresholds": {str(r["site"]): r["threshold_wh"] for r in ranked},
                "forward_evaluations": len(model._set_cache),
            })

            # Part 3 menu for this origin (static from initial phase, refreshed now).
            sites = sorted({site for terminals in graph.terminals for site in terminals})
            if phase_index == 0:
                static_menu[origin_edge] = _capture_keyed_paths(
                    graph, source, menu_site_paths(graph, source, sites, paths_per_site=2))
            started = perf_counter_ns()
            refreshed = menu_site_paths(graph, source, sites, paths_per_site=2)
            menu_generation_ms = millis(started)
            exact = {int(s): v for s, v in per_origin[-1]["site_thresholds"].items()}
            for label_kind, menu in (("static", None), ("refreshed", refreshed)):
                priced = (
                    _price_keyed_paths(active, origin_edge, static_menu[origin_edge])
                    if label_kind == "static"
                    else menu_thresholds(graph, source, menu)
                )
                values = sorted(priced.values())
                exact_values = sorted(exact.values())
                coverage = []
                for battery in batteries:
                    coverage.append({
                        "battery_wh": battery,
                        "exact_sites": int(len(model.sites_at(battery, source))),
                        "menu_sites": int(sum(1 for v in priced.values() if v <= battery)),
                    })
                part3.append({
                    "phase": phase, "origin": origin_edge, "menu": label_kind,
                    "menu_generation_ms": menu_generation_ms if label_kind == "refreshed" else None,
                    "menu_thresholds": {str(s): v for s, v in priced.items()},
                    "exact_thresholds": {str(s): v for s, v in exact.items()},
                    "gap_first_wh": (values[0] - exact_values[0]) if values and exact_values else None,
                    "gap_second_wh": (values[1] - exact_values[1]) if len(values) > 1 and len(exact_values) > 1 else None,
                    "coverage": coverage,
                })

        cumulative = []
        for count in (1, 4, 8):
            subset = per_origin[:count]
            index_total = graph_build["labels_ms"] + sum(r["index_query_ms"] for r in subset) if phase_index == 0 else sum(r["index_query_ms"] for r in subset)
            forward_total = model_ms + sum(r["forward_threshold_ms"] + r["forward_known_ms"] for r in subset)
            demand_total = sum(r["demand_ms"] for r in subset)
            cumulative.append({
                "origins": count, "index_total_ms": index_total,
                "forward_total_ms": forward_total, "demand_total_ms": demand_total,
            })
        part2.append({
            "phase": phase, "update": update_stats, "graph_build": graph_build,
            "forward_model_ms": model_ms, "per_origin": per_origin, "cumulative": cumulative,
            "states": len(graph.states), "arcs": len(graph.arcs),
        })
        del model, demand
    return part2, part3


def run():
    manifest = read(MANIFEST)
    inp = inputs()
    release = inp[0]
    rows = {"manifest": manifest, "part1": [], "part2": [], "part3": []}
    for draw in range(8):
        rows["part1"].extend(_run_part1_sequence(inp, release, draw))
        write(ROWS_PATH, rows)
        print(f"part1 sequence {draw} done ({len(rows['part1'])} rows)", flush=True)
    part2, part3 = _run_part2_and_3(inp, release)
    rows["part2"], rows["part3"] = part2, part3
    write(ROWS_PATH, rows)
    print("decisive panel complete", flush=True)
    return rows


def _bootstrap_median(values, seed=20261203, resamples=2000):
    import random

    if not values:
        return None
    rng = random.Random(seed)
    medians = sorted(median(rng.choice(values) for _ in values) for _ in range(resamples))
    return {
        "median": median(values),
        "lo": medians[int(0.025 * resamples)],
        "hi": medians[int(0.975 * resamples)],
        "n": len(values),
    }


def _write_summary(summary):
    """Write the decisive summary without erasing amendment evidence.

    The part1_fresh_process block is owned by decisive_fresh.analyze;
    carrying it over keeps the rerun order (decisive analyze executed
    after fresh analyze) from silently deleting deposited evidence.
    Immutable inputs and derived outputs stay separate: this module owns
    parts 1-3, decisive_fresh owns the fresh-process block.
    """
    if SUMMARY_PATH.exists():
        previous = read(SUMMARY_PATH)
        if "part1_fresh_process" in previous:
            summary["part1_fresh_process"] = previous["part1_fresh_process"]
    write(SUMMARY_PATH, summary)


def analyze(rows=None):
    rows = rows or read(ROWS_PATH)
    part1 = rows["part1"]
    # Correctness: signatures must agree across methods per sequence/repeat/phase.
    by_cell = defaultdict(set)
    for row in part1:
        by_cell[(row["sequence"], row["repeat"], row["phase"])].add(
            (row["rows_signature"]["thresholds"], row["rows_signature"]["witnesses"]))
    mismatches = {str(k): len(v) for k, v in by_cell.items() if len(v) != 1}
    replays_ok = all(row["witness_replay_ok"] in (True, None) for row in part1)

    sequences = {}
    for draw in range(8):
        per_method = {}
        for method in METHODS:
            cells = [r for r in part1 if r["sequence"] == draw and r["method"] == method]
            by_repeat = defaultdict(list)
            for row in cells:
                by_repeat[row["repeat"]].append(row)
            totals = [sum(r["solver_service_ms"] for r in by_repeat[rep]) for rep in sorted(by_repeat)]
            nonempty = [
                sum(r["solver_service_ms"] for r in by_repeat[rep] if r["phase"] != "empty control")
                for rep in sorted(by_repeat)
            ]
            per_method[method] = {"total_ms_median": median(totals), "nonempty_ms_median": median(nonempty)}
        fastest = min(per_method, key=lambda m: per_method[m]["total_ms_median"])
        sequences[str(draw)] = {
            "per_method": per_method,
            "fastest": fastest,
            "ratio_repair_vs_fastest_exact": None,
        }
    ratios = []
    for draw in range(8):
        entry = sequences[str(draw)]["per_method"]
        best_other = min(v["total_ms_median"] for m, v in entry.items() if m != "index-repair")
        ratios.append(entry["index-repair"]["total_ms_median"] / best_other if best_other else float("inf"))
    adaptive_ratios = []
    for draw in range(8):
        entry = sequences[str(draw)]["per_method"]
        best_other = min(v["total_ms_median"] for m, v in entry.items() if m != "index-adaptive")
        adaptive_ratios.append(entry["index-adaptive"]["total_ms_median"] / best_other if best_other else float("inf"))

    part2 = rows["part2"]
    break_even = {}
    for phase_row in part2:
        found = None
        for cell in phase_row["cumulative"]:
            if cell["index_total_ms"] <= cell["forward_total_ms"]:
                found = cell["origins"]
                break
        break_even[phase_row["phase"]] = found

    part3 = rows["part3"]
    gaps = [r["gap_first_wh"] for r in part3 if r["gap_first_wh"] is not None]
    gaps2 = [r["gap_second_wh"] for r in part3 if r["gap_second_wh"] is not None]
    coverage_rows = [c for r in part3 for c in r["coverage"]]
    menu_misses = sum(1 for c in coverage_rows if c["menu_sites"] < c["exact_sites"])
    adaptive_modes = defaultdict(int)
    for row in part1:
        info = row["update"].get("adaptive")
        if info:
            adaptive_modes[info["mode"]] += 1

    summary = {
        "correctness": {"signature_mismatch_cells": mismatches, "witness_replays_ok": replays_ok},
        "part1": {
            "sequences": sequences,
            "repair_ratio_vs_fastest_other": _bootstrap_median(ratios),
            "adaptive_ratio_vs_fastest_other": _bootstrap_median(adaptive_ratios),
            "adaptive_modes": dict(adaptive_modes),
            "states_final": [r["update"]["states"] for r in part1[-12:]],
        },
        "part2": {
            "break_even_origins": break_even,
            "cumulative": {r["phase"]: r["cumulative"] for r in part2},
            "forward_model_ms": {r["phase"]: r["forward_model_ms"] for r in part2},
        },
        "part3": {
            "gap_first_wh": {"median": median(gaps) if gaps else None, "max": max(gaps) if gaps else None, "n": len(gaps)},
            "gap_second_wh": {"median": median(gaps2) if gaps2 else None, "max": max(gaps2) if gaps2 else None, "n": len(gaps2)},
            "coverage_cells": len(coverage_rows),
            "menu_below_exact_cells": menu_misses,
        },
    }
    _write_summary(summary)
    print(json.dumps(summary, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "analyze"])
    args = parser.parse_args()
    if args.command == "run":
        run()
    else:
        analyze()


if __name__ == "__main__":
    main()
