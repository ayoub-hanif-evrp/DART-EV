"""Compact matched lifecycle on bounded InTAS topology (algorithmic generalization)."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache
from dart_ev.flagship.scenario_digest import scenario_content_digest
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.fair_campaign import make_field, topology_with_origins, _query_maintained
from dart_ev.realism.models import Field
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _ms

ROOT = Path(__file__).resolve().parents[3]
TOPO = ROOT / "datasets" / "intas_ingolstadt" / "topology_bounded.json"
OUT = ROOT / "results" / "flagship" / "confirmatory" / "intas"


def _minimal_fit(topology):
    # Empty hist → free-flow fallback in Field._travel_tick
    return {
        "traffic": {"normal": {}, "rush_hour": {}},
        "motion": {
            "boundary_mps": {e: float(row[1]) for e, row in topology["roads"].items()},
            "dwell_fraction": {},
            "insertion_s": {},
        },
    }


def _config():
    return {
        "lag_s": 2, "bin_s": 5, "recent_window_s": 30, "recent_horizon_s": 10,
        "minimum_support": 3, "prior_strength": 1.0,
        "energy_ticks_per_wh": 10, "reserve_wh": 5.0,
        "distance_wh_per_m": 0.14,
    }


def _vehicle():
    return {
        "capacity_wh": 26800, "mass_kg": 1500, "rotating_mass_kg": 32,
        "drag_coefficient": 0.3, "resistance_area_m2": 2.0, "rolling_coefficient": 0.01,
        "propulsion_efficiency": 0.9, "recuperation_efficiency": 0.7, "auxiliary_w": 800,
    }


def run_compact_panel(*, revisions: int = 40, k: int = 2, budget: int = 300, step: int = 5):
    OUT.mkdir(parents=True, exist_ok=True)
    topology = json.loads(TOPO.read_text(encoding="utf-8"))
    origins = list(topology["origins"])[:4]
    topo = topology_with_origins(topology, origins)
    fit = _minimal_fit(topo)
    config, vehicle = _config(), _vehicle()
    issue = 0
    field0 = Field(topo, config, vehicle, fit, (), "normal", issue, None)
    corridor = topo["corridors"]["I1"]
    limits = {"max_index_states": 200_000, "max_index_arcs": 800_000}

    def field_for(i):
        if i % 2 == 0:
            event = dict(corridor)
            event.update({"on": issue + 10, "off": issue + 100, "speed": 1.5})
            return Field(topo, config, vehicle, fit, (), "normal", issue, event)
        return field0

    footprint = OnlineFootprint(topo)
    methods = {}
    # cold builds
    idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
    rebuild = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
    dem_g = OnlineGraphMaintainer(footprint, field0, origins, budget, step, limits)
    sel_g = OnlineGraphMaintainer(footprint, field0, origins, budget, step, limits)
    snap_g = OnlineGraphMaintainer(footprint, field0, origins, budget, step, limits)
    selective = SelectiveDemandCache(sel_g.graph, k)
    snapshot = BoundedSnapshotCache(max_entries=32)
    demand = DemandDrivenBackward(dem_g.graph, k)

    totals = {m: 0.0 for m in (
        "index-topk", "index-rebuild", "demand-maintained", "selective-demand", "snapshot-cache")}
    mismatches = 0
    current = field0

    def query_all():
        nonlocal demand, mismatches
        out_r, _, _ = _query_maintained(idx.index, idx.sources, "index-topk", k)
        out_b, _, _ = _query_maintained(rebuild.index, rebuild.sources, "index-rebuild", k)
        out_d = {o: [lab.need_wh for lab in demand.labels(s)] for o, s in dem_g.sources.items()}
        out_s = {o: [lab.need_wh for lab in selective.labels(s)] for o, s in sel_g.sources.items()}
        dig = scenario_content_digest(
            topology=topo, field=current, origins=origins, budget=budget, step=step, k=k)
        out_snap = snapshot.query_batch(snap_g.graph, snap_g.sources, k, content_digest=dig)
        for origin in out_r:
            if not (list(out_r[origin]) == list(out_b[origin]) == list(out_d[origin])
                    == list(out_s[origin]) == list(out_snap[origin])):
                mismatches += 1
        return out_r

    # time full lifecycle per method roughly by accumulating shared loop with per-method timers
    # Simpler: one loop updating all (dev compact panel; document same-process limitation)
    t0 = perf_counter_ns()
    query_all()
    for i in range(revisions):
        current = field_for(i)
        started = perf_counter_ns()
        idx.update(current, traffic="historical", rebuild=False)
        totals["index-topk"] += _ms(started)
        started = perf_counter_ns()
        rebuild.update(current, traffic="historical", rebuild=True)
        totals["index-rebuild"] += _ms(started)
        started = perf_counter_ns()
        dem_g.update(current, traffic="historical")
        demand = DemandDrivenBackward(dem_g.graph, k)
        totals["demand-maintained"] += _ms(started)
        started = perf_counter_ns()
        st = sel_g.update(current, traffic="historical")
        selective.observe_apply(set(st.get("dirty") or []), None)
        totals["selective-demand"] += _ms(started)
        started = perf_counter_ns()
        snap_g.update(current, traffic="historical")
        totals["snapshot-cache"] += _ms(started)
        started = perf_counter_ns()
        query_all()
        q = _ms(started)
        # attribute query share equally for compact panel disclosure
        for m in totals:
            totals[m] += q / 5.0
    wall = _ms(t0)
    report = {
        "status": "ok" if mismatches == 0 else "mismatch",
        "network": "intas_ingolstadt_bounded_v1",
        "revisions": revisions,
        "mismatches": mismatches,
        "update_plus_shared_query_ms": {m: round(v, 3) for m, v in totals.items()},
        "wall_ms": round(wall, 3),
        "disclosure": (
            "Compact same-process panel for algorithmic generalization; "
            "not isolated-process confirmatory. Free-flow + restriction events; "
            "synthetic stations; no Casablanca calibration transfer."
        ),
        "snapshot_costs": {
            "hits": snapshot.costs.hits, "misses": snapshot.costs.misses,
            "digest_ms": round(snapshot.costs.digest_ms, 3),
        },
    }
    (OUT / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run_compact_panel(), indent=2))
