"""Bounded SUMO diagnostic for the decisive menu gap (amendment 01, S6).

Part 3 found one (origin, restriction) case where an exactly reachable site
is absent from the static menu.  This module replays, on 4 fresh paired
background draws (seeds 289001-289007, disjoint from every existing split),
the exact witness route and the best refreshed-menu route for that site at
a starting charge of 16,080 Wh (6% of the 26.8 kWh pack; the exact
threshold is 14,984 Wh).  Selection used forecast information only.
Raw SUMO trees stay in tmp/menu-diagnostic; only compact outcomes are
deposited in results/source/menu_diagnostic.json.
"""

import json
from pathlib import Path

from dart_ev.incremental.casablanca import _demand
from dart_ev.incremental.units import energy_schema, soc_fraction, ticks_to_wh
from dart_ev.incremental.schema import checksum, digest, read, write
from dart_ev.realism import replay
from dart_ev.realism.decisive import BUDGET, K, STEP
from dart_ev.realism.decisive_extensions import _origins, _setting
from dart_ev.incremental.forward_search import menu_site_paths, path_threshold
from dart_ev.realism.online import OnlineIndex
from dart_ev.realism.release_study import inputs, route_at

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "tmp/menu-diagnostic"
ORIGIN, SITE = "1499531393", 0
ISSUE, HORIZON, SOC_TICKS = 900, 300, 16080
TICKS_PER_WH = 10  # configs/corrected_protocol.yaml: energy_ticks_per_wh
SEEDS = (289001, 289003, 289005, 289007)


def _routes(inp, release):
    _, _, _, topology, _, _ = inp
    footprint, shot = _origins(topology)
    fields = _setting(inp, topology)
    active = OnlineIndex(footprint, fields[0][1], shot, BUDGET, STEP, release["limits"], k=K)
    active.update(fields[1][1], traffic="historical", rebuild=False)
    graph = active.index.graph
    source = active.sources[ORIGIN]
    thresholds = {label.site: label.need_wh for label in active.index.labels(source)}
    if thresholds.get(SITE) != 14984:
        raise ValueError(f"panel threshold not reproduced: {thresholds}")
    row = next(r for r in active.query() if r["origin"] == ORIGIN)
    exact_edges = row["paths"][row["sites"].index(SITE)]
    sites = sorted({s for terminals in graph.terminals for s in terminals})
    menu = menu_site_paths(graph, source, sites, paths_per_site=2)
    priced = [(path_threshold(graph, source, arcs)[0], arcs) for arcs in menu[SITE]]
    priced = [(value, arcs) for value, arcs in priced if value is not None]
    menu_value, menu_arcs = min(priced)
    menu_edges = [graph.states[graph.arcs[a].arc.source][0].removeprefix("start:")
                  for a in menu_arcs]
    return (route_at(topology, exact_edges, SITE, ORIGIN, "diag-exact"),
            route_at(topology, menu_edges, SITE, ORIGIN, "diag-menu"),
            {"exact_threshold_wh": ticks_to_wh(thresholds[SITE], TICKS_PER_WH),
             "menu_threshold_wh": ticks_to_wh(menu_value, TICKS_PER_WH),
             "capacity_ticks": graph.grid.capacity_wh,
             "exact_edges": len(exact_edges), "menu_edges": len(menu_edges)})


def main():
    inp = inputs()
    release, _, _, topology, _, replay_cfg = inp
    exact_route, menu_route, route_info = _routes(inp, release)
    print("routes", route_info, flush=True)
    capacity_wh = ticks_to_wh(route_info.pop("capacity_ticks"), TICKS_PER_WH)
    initial_soc = soc_fraction(ticks_to_wh(SOC_TICKS, TICKS_PER_WH), capacity_wh)
    geometry = read(ROOT / "datasets/casablanca_sumo/geometry.json")
    (RAW / "demand").mkdir(parents=True, exist_ok=True)
    jobs = []
    for i, seed in enumerate(SEEDS):
        source = ROOT / geometry["demands"]["normal"]
        if checksum(source) != geometry["demand_sha256"]["normal"]:
            raise ValueError("original demand mismatch")
        destination = RAW / "demand" / f"diag-{i}.rou.xml"
        demand = _demand(source, destination, seed, 40)
        event = [topology["corridors"]["U1"] | {"on": ISSUE + 15, "off": ISSUE + HORIZON - 15}]
        monitors = sorted({edge for row in topology["routes"] if row["kind"] == "fast"
                           for edge in row["edges"]})
        jobs.append({"draw": f"diag-{i}", "index": i, "split": "diag", "condition": "normal",
                     "arm": "U1",
                     "spec": {"network": str(ROOT / geometry["network"]), "demand": str(destination),
                              "network_sha256": geometry["network_sha256"],
                              "demand_sha256": demand["sha256"], "seed": seed + 1,
                              "end": 1500, "state_at": [ISSUE], "event": event,
                              "measure_edges": monitors}})
    controls = replay.run_controls(RAW, replay_cfg, topology, jobs, 1)
    print("controls done", flush=True)
    plans = []
    for i in range(len(SEEDS)):
        for kind, route in (("exact", exact_route), ("menu", menu_route)):
            plans.append({"id": f"diag-{i}-{kind}", "draw": f"diag-{i}", "arm": "U1",
                          "condition": "normal", "route": route, "issue_s": ISSUE,
                          "deadline_s": ISSUE + HORIZON, "budget_s": HORIZON,
                          "initial_soc": initial_soc, "scope": "menu-diagnostic"})
    job_table = {(job["draw"], job["arm"]): job for job in jobs}
    outcomes = []
    for case in plans:
        outcome = replay._run_probe(RAW, replay_cfg, digest(plans), controls, job_table, 900, case)
        summary = outcome.get("summary") or {}
        outcomes.append({
            "id": case["id"], "draw": case["draw"],
            "route_kind": case["id"].rsplit("-", 1)[1],
            "status": outcome["status"], "prefix_matched": outcome.get("prefix_matched"),
            "arrival_s": summary.get("arrival_s"),
            "time_feasible": summary.get("time_feasible"),
            "reserve_feasible": summary.get("reserve_feasible"),
            "minimum_wh": (outcome.get("physical") or {}).get("minimum_wh"),
        })
        print(case["id"], outcomes[-1], flush=True)
    write(ROOT / "results/source/menu_diagnostic.json", {
        "selection": "forecast information only; single static-menu miss case from decisive part 3",
        "origin": ORIGIN, "site": SITE, "issue_s": ISSUE, "deadline_s": ISSUE + HORIZON,
        "initial_charge_wh": ticks_to_wh(SOC_TICKS, TICKS_PER_WH),
        "seeds": list(SEEDS), "routes": route_info,
        "units": energy_schema(ticks_per_wh=TICKS_PER_WH, capacity_wh=capacity_wh,
                               reserve_wh=1340, note="outcomes are SUMO physical Wh"),
        "outcomes": outcomes,
    })
    print("diagnostic complete")


if __name__ == "__main__":
    main()
