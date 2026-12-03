"""Development diagnostic: does the archived static-menu miss survive
correct physical repricing? (Review step 5, plan item 4.)

Reconstructs the decisive part-3 setting for the single archived miss
group (origin 1499531393, restriction phase, static menu), validates the
reconstruction against the deposited rows (exact thresholds, flawed
keyed menu thresholds and coverage must reproduce), then reprices the
same captured physical sequences with dart_ev.realism.menu_replay and
prices matched refreshed menus at 2/3/5/10 paths per site.

This is a development diagnostic on ONE origin/forecast group: its five
battery cells are correlated, not independent failures.  It is not a
confirmatory result and does not replace the frozen Step 6 protocol.
Writes results/verification/menu_repricing.json (ticks converted to Wh
only here, through dart_ev.incremental.units).
"""

import json
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dart_ev.incremental.schema import read  # noqa: E402
from dart_ev.incremental.units import ticks_to_wh  # noqa: E402
from dart_ev.realism.decisive import (  # noqa: E402
    BATTERY_FRACTIONS, BUDGET, K, STEP, _capture_keyed_paths, _make_factory,
    _price_keyed_paths)
from dart_ev.incremental.forward_search import ForwardModel, menu_site_paths, menu_thresholds  # noqa: E402
from dart_ev.realism.menu_replay import capture_menu, generate_menu, price_menu  # noqa: E402
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineIndex  # noqa: E402
from dart_ev.realism.release_study import inputs  # noqa: E402

TARGET = "1499531393"
OUT = ROOT / "results/verification/menu_repricing.json"


def millis(start):
    return round((perf_counter_ns() - start) / 1e6, 3)


def coverage(priced, model, source, batteries):
    return [{"battery_ticks": b,
             "battery_wh": ticks_to_wh(b, 10),
             "exact_sites": int(len(model.sites_at(b, source))),
             "menu_sites": int(sum(1 for v in priced.values() if v <= b))}
            for b in batteries]


def gap(sorted_values, sorted_exact, rank, units):
    if len(sorted_values) <= rank or len(sorted_exact) <= rank:
        return None
    ticks = sorted_values[rank] - sorted_exact[rank]
    return {"ticks": ticks, "wh": ticks_to_wh(ticks, units)}


def main():
    inp = inputs()
    release, topology = inp[0], inp[3]
    footprint = OnlineFootprint(topology)
    shot = sorted(topology["origins"], key=lambda p: (footprint.optimistic[p], p))
    make = _make_factory(inp)
    condition, issue = "normal", 900
    corridor = topology["corridors"]["U1"]
    event = corridor | {"on": issue + 15, "off": issue + BUDGET - 15}
    initial = make(condition, issue)
    restricted = make(condition, issue, (), event)
    units = restricted.units

    active = OnlineIndex(footprint, initial, shot, BUDGET, STEP, release["limits"], k=K)
    graph0 = active.index.graph
    source0 = active.sources[TARGET]
    sites = sorted({s for terms in graph0.terminals for s in terms})
    started = perf_counter_ns()
    menu2 = menu_site_paths(graph0, source0, sites, paths_per_site=2)
    capture_ms = millis(started)
    keyed = _capture_keyed_paths(graph0, source0, menu2)
    physical = capture_menu(graph0, source0, menu2)

    active.update(restricted, traffic="historical")
    graph1 = active.index.graph
    source1 = active.sources[TARGET]
    model = ForwardModel(graph1)
    exact = {row["site"]: row["threshold_wh"] for row in model.rank_thresholds(source1, K)}
    capacity = graph1.grid.capacity_wh
    batteries = [round(f * capacity) for f in BATTERY_FRACTIONS]

    old_priced = _price_keyed_paths(active, TARGET, keyed)
    view = CostView(footprint, restricted, STEP, BUDGET, "historical")
    started = perf_counter_ns()
    corrected, replays = price_menu(view, ("start:" + TARGET, 0), physical)
    corrected_ms = millis(started)

    refreshed = {}
    for limit in (2, 3, 5, 10):
        started = perf_counter_ns()
        menu_r = generate_menu(graph1, source1, sites, limit)
        generation_ms = millis(started)
        started = perf_counter_ns()
        priced_r, _ = price_menu(view, ("start:" + TARGET, 0), menu_r)
        values_r, exact_values = sorted(priced_r.values()), sorted(exact.values())
        refreshed[str(limit)] = {
            "priced_ticks": {str(s): v for s, v in sorted(priced_r.items())},
            "gap_first": gap(values_r, exact_values, 0, units),
            "gap_second": gap(values_r, exact_values, 1, units),
            "menu_size": {str(s): len(p) for s, p in menu_r.items()},
            "generation_ms": generation_ms, "pricing_ms": millis(started),
            "coverage": coverage(priced_r, model, source1, batteries),
        }
    # Same-grid matched check: replay pricing of the refreshed 2-menu must
    # equal expanded-graph menu pricing on the restricted graph.
    graph_priced_2 = menu_thresholds(graph1, source1,
                                     menu_site_paths(graph1, source1, sites, paths_per_site=2))
    replay_priced_2 = {int(s): v for s, v in refreshed["2"]["priced_ticks"].items()}

    deposited = read(ROOT / "results/source/decisive_rows.json")
    row = next(r for r in deposited["part3"] if r["origin"] == TARGET
               and r["phase"] == "restriction" and r["menu"] == "static")
    validation = {
        "exact_thresholds_match": {str(s): v for s, v in exact.items()} == row["exact_thresholds"],
        "old_menu_thresholds_match": {str(s): v for s, v in old_priced.items()} == row["menu_thresholds"],
        "old_coverage_match": coverage(old_priced, model, source1, batteries) == [
            {"battery_ticks": c["battery_wh"], "battery_wh": ticks_to_wh(c["battery_wh"], 10),
             "exact_sites": c["exact_sites"], "menu_sites": c["menu_sites"]}
            for c in row["coverage"]],
    }

    def method_block(priced):
        values, exact_values = sorted(priced.values()), sorted(exact.values())
        first = gap(values, exact_values, 0, units)
        if first is not None:
            first["pct_capacity"] = round(100 * first["wh"] / ticks_to_wh(capacity, units), 4)
        return {"priced_ticks": {str(s): v for s, v in sorted(priced.items())},
                "priced_wh": {str(s): ticks_to_wh(v, units) for s, v in sorted(priced.items())},
                "gap_first": first,
                "gap_second": gap(values, exact_values, 1, units),
                "coverage": coverage(priced, model, source1, batteries)}

    corrected_block = method_block(corrected)
    corrected_block["replay_rejections"] = [
        {"site": r["site"], "reason": r["reason"], "nodes": r["nodes"]}
        for r in replays if r["status"] != "feasible"]
    old_block = method_block(old_priced)
    misses = {
        "old_keyed": sum(1 for c in old_block["coverage"] if c["menu_sites"] < c["exact_sites"]),
        "corrected_static": sum(1 for c in corrected_block["coverage"]
                                if c["menu_sites"] < c["exact_sites"]),
        "refreshed_2": sum(1 for c in refreshed["2"]["coverage"]
                           if c["menu_sites"] < c["exact_sites"]),
        "refreshed_10": sum(1 for c in refreshed["10"]["coverage"]
                            if c["menu_sites"] < c["exact_sites"]),
    }
    receipt = {
        "kind": "development diagnostic (not confirmatory): archived static-menu "
                "miss under correct physical repricing",
        "case": {"origin": TARGET, "phase": "restriction", "menu": "static",
                 "condition": condition, "issue_s": issue, "budget_s": BUDGET,
                 "step_s": STEP, "ticks_per_wh": units,
                 "capacity_wh": ticks_to_wh(capacity, units)},
        "validation_against_deposit": validation,
        "denominators": {"battery_cells": len(batteries), "independent_groups": 1,
                         "note": "one origin x one forecast revision; battery cells "
                                 "are correlated and are not independent failures"},
        "exact_thresholds_wh": {str(s): ticks_to_wh(v, units) for s, v in exact.items()},
        "old_keyed_static": old_block,
        "corrected_static": corrected_block,
        "refreshed": refreshed,
        "refreshed_replay_vs_graph_pricing_match": replay_priced_2 == graph_priced_2,
        "miss_cells_of_5": misses,
        "menu_capture_ms": capture_ms, "corrected_pricing_ms": corrected_ms,
        "verdict": ("the archived miss does not survive correct physical repricing"
                    if misses["corrected_static"] == 0 and misses["old_keyed"] > 0 else
                    "see miss_cells_of_5"),
        "panel_context_historical": "decisive part 3 (flawed keyed method, Wh-corrected "
                                    "in step 2): 21 comparable first-gap cells "
                                    "(15 positive, 6 zero), median 4.6 Wh, max 26.8 Wh; "
                                    "5/160 battery cells from this single group; "
                                    "corrected gaps are far below the 51 Wh typical "
                                    "fresh prediction error, so no physical saving "
                                    "is inferred",
    }
    OUT.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"validation": validation, "miss_cells_of_5": misses,
                      "corrected_gap_first": corrected_block["gap_first"],
                      "old_gap_first": old_block["gap_first"],
                      "replay_match": replay_priced_2 == graph_priced_2}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
