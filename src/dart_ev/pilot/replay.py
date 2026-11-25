"""Replay saved pilot witnesses."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import config_path, results_dir
from dart_ev.routing.replay import replay_journey
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json


def replay_pilot_outcomes(force: bool = False) -> dict[str, Any]:
    in_csv = results_dir() / "pilot_outcomes.csv"
    out_json = results_dir() / "pilot_replay_validation.json"
    if out_json.is_file() and not force:
        return json.loads(out_json.read_text(encoding="utf-8"))
    if not in_csv.is_file():
        return {"status": "blocked", "reason": "pilot_outcomes.csv missing"}

    df = pd.read_csv(in_csv)
    graph = get_cached_graph()
    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    b = float(cfg.get("safety_margin", {}).get("primary_b_fraction", 0.05))
    profiles = load_profiles()

    from dart_ev.pilot.run import _load_sites, _energy_params

    sites = _load_sites()
    rows = []
    for _, r in df.iterrows():
        if pd.isna(r.get("route_edges")):
            continue
        edges = str(r["route_edges"]).split()
        scenario = str(r.get("scenario", "normal"))
        bins = load_scenario_cost_bins(scenario)
        cost = EdgeCostModel(graph, scenario_bins=bins)
        profile = str(r.get("profile"))
        ep, usable = _energy_params(profile)
        rep = replay_journey(
            graph,
            cost,
            ep,
            edges,
            float(r["departure_s"]),
            sites=sites,
            k=int(r.get("k", 1)),
            b_fraction=b,
            usable_capacity_kwh=usable,
            mode=str(r.get("mode", "causal")),
        )
        rows.append(
            {
                "od_id": r.get("od_id"),
                "policy": r.get("policy"),
                "independent_legal": rep.legal,
                "independent_prefix_ok": rep.prefix_ok,
                "Qk_replayed": rep.Qk_soc_fraction,
            }
        )

    mismatches = sum(
        1
        for i, row in enumerate(rows)
        if i < len(df)
        and abs(row["Qk_replayed"] - float(df.iloc[i].get("Qk_soc_fraction", float("nan")))) > 1e-6
    )
    summary = {
        "status": "ok",
        "replayed_rows": len(rows),
        "qk_mismatch_count": mismatches,
        "rows": rows,
    }
    atomic_write_json(out_json, summary)
    return summary