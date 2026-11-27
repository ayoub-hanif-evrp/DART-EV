"""Recount Stage 4 production site-query certification modes on a bounded subset."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

from dart_ev.accessibility.rcsp import energy_constrained_shortest_path
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.stage4.drainage import load_stage4_cost_bins
from dart_ev.traffic.costs import EdgeCostModel
from dart_ev.util.atomic_io import atomic_write_json


def run_rcsp_cert_audit(*, n_dest: int = 12) -> dict:
    cfg = yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))
    freeze = json.loads((project_root() / "results" / "stage4" / "freeze.json").read_text(encoding="utf-8"))
    dests = list(freeze.get("probe_destinations_dev") or freeze["primary_destinations"])[:n_dest]
    graph = get_cached_graph()
    sites = load_sites_for_profile(cfg["vehicle"]["primary_profile"], conservative=True, inventory_version=cfg["inventory"]["version"])
    alpha = float(cfg["energy"]["primary_alpha_kwh_per_km"])
    B = float(cfg["vehicle"]["usable_capacity_kwh"]) * (0.30 - 0.05)
    age = 300.0
    label_cap = int(cfg["budget"]["rcsp_label_cap"])
    counts: Counter = Counter()
    n = 0
    for scenario in cfg["cohort"]["scenarios_development"]:
        bins = load_stage4_cost_bins(scenario)
        cost = EdgeCostModel(graph, scenario_bins=bins)
        for depart in cfg["cohort"]["departures_seconds"]:
            snap = cost.build_snapshot(float(depart), max_age_s=age)

            def time_of(eid, _s=snap):
                tt, _, _ = _s.travel_time(eid, graph.edges[eid].free_flow_time_s)
                return tt

            ep = EnergyParams(alpha, 0.0)

            def energy_of(eid):
                return ep.edge_energy_kwh(graph.edges[eid].length_m, time_of(eid))

            for dest in dests:
                for s in sites:
                    se = str(s.get("snapped_edge") or "")
                    if not se:
                        continue
                    pr = energy_constrained_shortest_path(
                        graph, dest, se, time_of=time_of, energy_of=energy_of, budget_kwh=B, label_cap=label_cap
                    )
                    n += 1
                    note = pr.witness_note or pr.status
                    if pr.status == "ok" and "unconstrained_time_feasible" in note:
                        counts["unconstrained_time_feasible"] += 1
                    elif pr.status == "infeasible" and "energy_shortest" in note:
                        counts["energy_infeasible_certified"] += 1
                    elif pr.status == "infeasible":
                        counts["infeasible_other"] += 1
                    elif pr.status == "unresolved":
                        counts["unresolved"] += 1
                    elif pr.status == "ok":
                        counts["full_rcsp_or_other_ok"] += 1
                    else:
                        counts[pr.status] += 1
    out = {
        "n_queries": n,
        "counts": dict(counts),
        "fractions": {k: v / n for k, v in counts.items()} if n else {},
        "note": "Binding for decisions requires removing energy constraint to change path/time; Stage4 energy_binding_any was 0% at SOC30%.",
    }
    atomic_write_json(project_root() / "results" / "stage4" / "rcsp_certification_audit.json", out)
    return out
