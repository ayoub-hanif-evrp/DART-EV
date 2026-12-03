"""Additive completion extensions for the decisive panel.

Implements configs/decisive_amendment_01.json (frozen before execution):
k=1 cells, a 600 s horizon, hypothetical site-count cells (10/25/50) and a
3-path menu sensitivity.  The frozen results in decisive_rows.json are
never modified; outputs land in decisive_extensions.json and
decisive_menu3.json.  Exact-method disagreement raises, as in part 2.

Recorded quantities are internal 0.1 Wh solver ticks despite ``*_wh``
names; physical Wh exports come only from the documented migration
(scripts/migrate_decisive_units.py, dart_ev.incremental.units).
"""

import argparse
from copy import deepcopy
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from dart_ev.incremental.forward_search import (
    DemandDrivenBackward, ForwardModel, menu_site_paths, menu_thresholds)
from dart_ev.incremental.schema import read, write
from dart_ev.realism.decisive import (
    BATTERY_FRACTIONS, BUDGET, K, STEP, _capture_keyed_paths, _make_factory,
    _price_keyed_paths)
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.models import Field
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, millis
from dart_ev.realism.release_study import inputs, prepared

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "results/source"


def _factory(inp, topology):
    fit, config, vehicle = prepared(inp)

    def make(condition, issue, data=(), disruption=None):
        return Field(topology, config, vehicle, fit, data, condition, issue, disruption)

    return make


def _setting(inp, topology, horizon=BUDGET):
    make = _factory(inp, topology)
    condition, issue = "normal", 900
    event = topology["corridors"]["U1"] | {"on": issue + 15, "off": issue + horizon - 15}
    return [("initial", make(condition, issue)),
            ("restriction", make(condition, issue, (), event))]


def _origins(topology):
    footprint = OnlineFootprint(topology)
    shot = sorted(topology["origins"], key=lambda p: (footprint.optimistic[p], p))
    return footprint, shot


def _cumulative(per_origin, build_labels_ms, model_ms, first_phase):
    rows = []
    for count in (1, 4, 8):
        subset = per_origin[:count]
        rows.append({
            "origins": count,
            "index_total_ms": (build_labels_ms if first_phase else 0.0)
                + sum(r["index_query_ms"] for r in subset),
            "forward_total_ms": model_ms
                + sum(r["forward_threshold_ms"] + r["forward_known_ms"] for r in subset),
            "demand_total_ms": sum(r["demand_ms"] for r in subset),
        })
    return rows


def _phase_block(active, phase_index, k, with_menu3=None, static_menu=None):
    """Per-origin exact comparisons on the current graph of ``active``."""
    graph = active.index.graph
    capacity = graph.grid.capacity_wh
    batteries = [round(f * capacity) for f in BATTERY_FRACTIONS]
    started = perf_counter_ns()
    model = ForwardModel(graph)
    model_ms = millis(started)
    demand = DemandDrivenBackward(graph, k)
    sites = sorted({site for terminals in graph.terminals for site in terminals})
    per_origin, menu_rows = [], []
    for origin_edge, source in active.sources.items():
        started = perf_counter_ns()
        active.index.query(source, capacity)
        index_ms = millis(started)
        started = perf_counter_ns()
        ranked = model.rank_thresholds(source, k)
        forward_threshold_ms = millis(started)
        started = perf_counter_ns()
        [model.known_charge(source, b, k) for b in batteries]
        forward_known_ms = millis(started)
        started = perf_counter_ns()
        demand_labels = demand.labels(source)
        demand_ms = millis(started)
        index_values = [label.need_wh for label in active.index.labels(source)][:k]
        if index_values != [r["threshold_wh"] for r in ranked]:
            raise ValueError(f"forward/index mismatch ({origin_edge})")
        if index_values != [label.need_wh for label in demand_labels]:
            raise ValueError(f"demand/index mismatch ({origin_edge})")
        per_origin.append({
            "origin": origin_edge, "index_query_ms": index_ms,
            "forward_threshold_ms": forward_threshold_ms,
            "forward_known_ms": forward_known_ms, "demand_ms": demand_ms,
            "thresholds_wh": index_values,
            "site_thresholds": {str(r["site"]): r["threshold_wh"] for r in ranked},
        })
        if with_menu3:
            if phase_index == 0:
                static_menu[origin_edge] = _capture_keyed_paths(
                    graph, source, menu_site_paths(graph, source, sites, paths_per_site=3))
            refreshed = menu_site_paths(graph, source, sites, paths_per_site=3)
            exact = {int(s): v for s, v in per_origin[-1]["site_thresholds"].items()}
            for kind, menu in (("static", None), ("refreshed", refreshed)):
                priced = (_price_keyed_paths(active, origin_edge, static_menu[origin_edge])
                          if kind == "static" else menu_thresholds(graph, source, menu))
                values, exact_values = sorted(priced.values()), sorted(exact.values())
                menu_rows.append({
                    "phase": "initial" if phase_index == 0 else "restriction",
                    "origin": origin_edge, "menu": kind, "paths_per_site": 3,
                    "menu_thresholds": {str(s): v for s, v in priced.items()},
                    "exact_thresholds": {str(s): v for s, v in exact.items()},
                    "gap_first_wh": (values[0] - exact_values[0]) if values and exact_values else None,
                    "gap_second_wh": (values[1] - exact_values[1])
                        if len(values) > 1 and len(exact_values) > 1 else None,
                    "coverage": [{
                        "battery_wh": b,
                        "exact_sites": int(len(model.sites_at(b, source))),
                        "menu_sites": int(sum(1 for v in priced.values() if v <= b)),
                    } for b in batteries],
                })
    return per_origin, model_ms, menu_rows


def _run_block(inp, release, topology, horizon, k, menu3=False):
    footprint, shot = _origins(topology)
    fields = _setting(inp, topology, horizon)
    active = OnlineIndex(footprint, fields[0][1], shot, horizon, STEP,
                         release["limits"], k=max(k, 2))
    build = dict(active.build)
    phases, static_menu, all_menu = {}, {}, []
    update_stats = None
    for phase_index, (phase, field) in enumerate(fields):
        if phase_index:
            update_stats = active.update(field, traffic="historical", rebuild=False)
        per_origin, model_ms, menu_rows = _phase_block(
            active, phase_index, k, with_menu3=menu3, static_menu=static_menu)
        all_menu += menu_rows
        phases[phase] = {
            "cumulative": _cumulative(per_origin, build["labels_ms"], model_ms, phase_index == 0),
            "forward_model_ms": model_ms, "per_origin": per_origin,
            "states": len(active.index.graph.states), "arcs": len(active.index.graph.arcs),
        }
    return {"build": build, "update": update_stats, "phases": phases}, all_menu


def _hypothetical_topology(topology, total):
    extra = total - len(topology["stations"])
    if extra <= 0:
        return topology, []
    x0, y0, x1, y1 = topology["bounds"]
    taken = {s["edge"] for s in topology["stations"]} | set(topology["origins"])
    candidates = []
    for edge, row in topology["roads"].items():
        length, points = row[0], row[2]
        if length < 80 or edge in taken:
            continue
        mx, my = points[len(points) // 2]
        cell = (min(4, int((mx - x0) / (x1 - x0) * 5)), min(4, int((my - y0) / (y1 - y0) * 5)))
        candidates.append((edge, length, cell))
    by_cell = {}
    for candidate in candidates:
        by_cell.setdefault(candidate[2], []).append(candidate)
    for cell in by_cell:
        by_cell[cell].sort(key=lambda c: -c[1])
    cells = sorted(by_cell, key=lambda c: (c[1], c[0]))  # row-major over (x, y) cells
    chosen, used = [], set()
    while len(chosen) < extra:
        progressed = False
        for cell in cells:
            for candidate in by_cell[cell]:
                if candidate[0] not in used:
                    used.add(candidate[0])
                    chosen.append(candidate)
                    progressed = True
                    break
            if len(chosen) >= extra:
                break
        if not progressed:
            break
    new_topology = deepcopy(topology)
    new_topology["stations"] = topology["stations"] + [{
        "site": f"hypothetical/H{i + 1:03d}", "edge": edge, "arrival_pos_m": length / 2,
        "name": "Hypothetical candidate site", "hypothetical": True,
    } for i, (edge, length, _) in enumerate(chosen)]
    return new_topology, [edge for edge, _, _ in chosen]


def _summarize_menu(rows):
    gaps = [r["gap_first_wh"] for r in rows if r["gap_first_wh"] is not None]
    gaps2 = [r["gap_second_wh"] for r in rows if r["gap_second_wh"] is not None]
    coverage = [c for r in rows for c in r["coverage"]]
    return {
        "gap_first_wh": {"median": median(gaps) if gaps else None,
                         "max": max(gaps) if gaps else None, "n": len(gaps)},
        "gap_second_wh": {"median": median(gaps2) if gaps2 else None,
                          "max": max(gaps2) if gaps2 else None, "n": len(gaps2)},
        "coverage_cells": len(coverage),
        "menu_below_exact_cells": sum(1 for c in coverage if c["menu_sites"] < c["exact_sites"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    release, _, _, topology, _, _ = inp = inputs()
    out = {}

    block, menu3_rows = _run_block(inp, release, topology, BUDGET, K, menu3=True)
    out["k1"] = _run_block(inp, release, topology, BUDGET, 1)[0]
    write(SOURCE / "decisive_menu3.json",
          {"summary": _summarize_menu(menu3_rows), "rows": menu3_rows})
    print("menu3 + k1 done", flush=True)

    try:
        out["horizon600"] = _run_block(inp, release, topology, 600, K)[0]
    except IndexLimit as error:
        out["horizon600"] = {"status": "resource_limit", "states": error.states, "arcs": error.arcs}
    print("horizon600 done", flush=True)

    site_counts = {}
    for total in (3, 10, 25, 50):
        topo2, chosen = _hypothetical_topology(topology, total)
        try:
            block, _ = _run_block(inp, release, topo2, BUDGET, K)
            block["hypothetical_edges"] = chosen
            site_counts[str(total)] = block
        except IndexLimit as error:
            site_counts[str(total)] = {"status": "resource_limit",
                                       "states": error.states, "arcs": error.arcs}
        print(f"site count {total} done", flush=True)
    out["site_counts"] = site_counts
    write(SOURCE / "decisive_extensions.json", out)
    print("extensions complete")


if __name__ == "__main__":
    main()
