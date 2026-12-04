"""Bounded resource preflight for the fair benchmark protocol (step 6).

Development data only: the sealed normal calibration field at issue 900 s
and the synthetic realism fixture.  No confirmatory timings, no holdout
outcomes.  Records which (origins, horizon, grid) cells complete under the
release caps, measures cold-build components, and writes a smoke receipt
that the equal-service adapters agree on a shared development graph.

Does not start the Step 7 campaign.
"""

import json
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from dart_ev.realism.benchmark_boundaries import boundary_contract  # noqa: E402
from dart_ev.realism.benchmark_design import (  # noqa: E402
    digest_origins, legal_origin_edges, origin_request_sets)
from dart_ev.realism.models import Field  # noqa: E402
from dart_ev.realism.online import OnlineFootprint, OnlineIndex  # noqa: E402
from dart_ev.realism.release_study import inputs, prepared  # noqa: E402
from dart_ev.realism.service_adapters import cross_check_exact  # noqa: E402
from dart_ev.realism.expansion import IndexLimit  # noqa: E402
from test_realism import fixture  # noqa: E402

OUT = ROOT / "results/verification/benchmark_smoke.json"
PROTOCOL = ROOT / "configs/review_benchmark_protocol.yaml"


def millis(start):
    return round((perf_counter_ns() - start) / 1e6, 3)


def topology_with_origins(base, origins):
    """Runtime topology view whose Footprint registers start: moves for ``origins``.

    The locked Footprint indexes start arcs only for ``topology['origins']``.
    Extending that list in a shallow copy is the supported way to build
    request graphs for sampled origin counts without editing locked code.
    """
    topo = dict(base)
    topo["origins"] = list(origins)
    return topo


def cold_build(base_topology, fit, config, vehicle, origins, budget, step, limits,
               *, condition="normal", issue=900, k=2):
    topo = topology_with_origins(base_topology, origins)
    footprint = OnlineFootprint(topo)
    field = Field(topo, config, vehicle, fit, [], condition, issue)
    started = perf_counter_ns()
    try:
        active = OnlineIndex(footprint, field, origins, budget, step, limits, k=k)
    except IndexLimit as error:
        return {"status": "resource_limit", "states": error.states, "arcs": error.arcs,
                "elapsed_ms": millis(started), "origins": len(origins),
                "budget_s": budget, "step_s": step, "origins_digest": digest_origins(origins)}
    build = dict(active.build)
    build.update({
        "status": "ok", "elapsed_ms": millis(started),
        "origins": len(origins), "budget_s": budget, "step_s": step,
        "peak_states": len(active.index.graph.states),
        "peak_arcs": len(active.index.graph.arcs),
        "origins_digest": digest_origins(origins),
    })
    return build, active


def synthetic_smoke():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    active = OnlineIndex(footprint, field, ["a"], 18, 1,
                         {"max_index_states": 2000, "max_index_arcs": 6000}, k=2)
    graph, source = active.index.graph, active.sources["a"]
    report = cross_check_exact(graph, source, 2, batteries=(2, 10, 20, 40))
    return {
        "fixture": "tests/test_realism.py::fixture",
        "states": len(graph.states), "arcs": len(graph.arcs),
        "cross_check_mismatches": report["mismatches"],
        "methods_checked": sorted(report["methods"]),
    }


def casablanca_preflight():
    inp = inputs()
    release, topology = inp[0], inp[3]
    footprint = OnlineFootprint(topology)
    fit, config, vehicle = prepared(inp)
    limits = release["limits"]
    legal = legal_origin_edges(footprint)
    sealed = list(topology["origins"])
    samples = origin_request_sets(footprint, (1, 2, 4, 8, 16, 32, 64), seed=20261204)
    cells = []
    # Bounded non-full-factorial from historical evidence + origin scaling.
    # Each origin count rebuilds its own request graph (not nested prefixes).
    plan = [
        (1, 300, 5), (2, 300, 5), (4, 300, 5), (8, 300, 5), (16, 300, 5),
        (32, 300, 5), (64, 300, 5),
        (1, 600, 5), (8, 600, 5), (16, 600, 5),
        (1, 300, 2), (1, 600, 2),  # fine-grid stress; 600/2 historically capped
        (1, 1200, 5), (1, 1800, 5),  # 20/30 min — historically capped
    ]
    for count, budget, step in plan:
        origins = samples.get(count)
        if origins is None:
            cells.append({"status": "blocked", "reason": "insufficient_legal_origins",
                          "origins": count, "budget_s": budget, "step_s": step,
                          "legal_origin_edges": len(legal)})
            continue
        result = cold_build(topology, fit, config, vehicle, origins, budget, step, limits)
        if isinstance(result, tuple):
            build, _ = result
            cells.append(build)
        else:
            cells.append(result)
    return {
        "legal_origin_edges": len(legal),
        "sealed_release_origins": sealed,
        "sealed_origins_digest": digest_origins(sealed),
        "origin_sampling_rule": "optimistic_quartiles",
        "origin_sampling_seed": 20261204,
        "sampled_origin_digests": {str(c): digest_origins(o) for c, o in samples.items()},
        "cells": cells,
        "historical_horizons_reference": "results/source/release_horizons.json",
    }


def main():
    smoke = synthetic_smoke()
    if smoke["cross_check_mismatches"]:
        print("SMOKE FAILED", smoke["cross_check_mismatches"][:2])
        return 1
    print("synthetic smoke: zero mismatches across", smoke["methods_checked"])
    print("casablanca preflight (development field, cold builds)...", flush=True)
    preflight = casablanca_preflight()
    for cell in preflight["cells"]:
        print(f"  origins={cell.get('origins')} {cell.get('budget_s')}s/{cell.get('step_s')}s "
              f"-> {cell.get('status')} states={cell.get('peak_states') or cell.get('states')} "
              f"ms={cell.get('elapsed_ms')}", flush=True)
    receipt = {
        "kind": "step-6 benchmark smoke + resource preflight (not confirmatory)",
        "boundary_contract": boundary_contract(),
        "synthetic_smoke": smoke,
        "casablanca_preflight": preflight,
        "protocol_path": "configs/review_benchmark_protocol.yaml",
        "menu_protocol": "configs/menu_protocol.yaml",
        "note": "Step 7 executes the frozen campaign; this receipt only sizes resources "
                "and proves adapter equivalence on development data.",
    }
    OUT.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
