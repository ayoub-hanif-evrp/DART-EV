"""Paired cross-regime energy probe panel (fixed geometries × 3 scenarios)."""
from __future__ import annotations

import json
import logging
import random
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_battery_totals, parse_tripinfo_rows
from dart_ev.energy.probes import (
    _run_scenario_with_probes,
    _shortest_path_edges,
    _write_probe_routes,
)
from dart_ev.network.graph import get_cached_graph, load_net_path
from dart_ev.paths import config_path, project_root, sumo_binary
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

SCENARIOS = ["normal", "rush_hour", "night"]
DEPARTURE_S = 1500
N_GEOMETRIES = 12
PROFILE = "dacia_spring_representative"


def _out_dir() -> Path:
    d = project_root() / "results" / "stage3" / "paired_probes"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _select_geometries(seed: int, n: int = N_GEOMETRIES) -> list[dict[str, Any]]:
    graph = get_cached_graph()
    nodes = list(graph.nx_digraph.nodes())
    rng = random.Random(seed)
    geoms: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    attempts = 0
    while len(geoms) < n and attempts < 8000:
        attempts += 1
        o, d = rng.sample(nodes, 2)
        if (o, d) in seen:
            continue
        path = _shortest_path_edges(graph, o, d)
        if not path or len(path) < 5:
            continue
        # Prefer mid-length routes (avoid tiny stubs)
        length_m = sum(graph.edges[e].length_m for e in path if e in graph.edges)
        if length_m < 800 or length_m > 15000:
            continue
        seen.add((o, d))
        geoms.append(
            {
                "geom_id": f"g{len(geoms):02d}",
                "origin_edge": o,
                "dest_edge": d,
                "edges": path,
                "n_edges": len(path),
                "length_m": length_m,
            }
        )
    return geoms


def run_paired_cross_regime_probes(*, force: bool = False, n_geometries: int = N_GEOMETRIES) -> dict[str, Any]:
    out = _out_dir()
    summary_path = out / "paired_probe_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    seed = int(cfg.get("seed", 20261125)) + 303  # distinct from Stage1 probe seed
    profiles_doc = load_profiles()
    geoms = _select_geometries(seed, n=n_geometries)
    atomic_write_json(out / "paired_geometries.json", {"seed": seed, "geometries": geoms})

    sumo = sumo_binary("sumo")
    if sumo is None:
        result = {"status": "blocked", "reason": "SUMO not available"}
        atomic_write_json(summary_path, result)
        return result

    net_path = load_net_path()
    scen_dir = _scenario_dir()
    all_rows: list[dict[str, Any]] = []
    runs: dict[str, Any] = {}

    for scenario in SCENARIOS:
        plan = []
        for g in geoms:
            plan.append(
                {
                    "probe_id": f"{g['geom_id']}_{scenario}_{DEPARTURE_S}_{PROFILE}",
                    "scenario": scenario,
                    "departure_s": DEPARTURE_S,
                    "profile": PROFILE,
                    "origin_edge": g["origin_edge"],
                    "dest_edge": g["dest_edge"],
                    "edges": g["edges"],
                    "geom_id": g["geom_id"],
                }
            )
        scen_out = out / scenario
        scen_out.mkdir(parents=True, exist_ok=True)
        probe_rou = scen_out / "probes.rou.xml"
        _write_probe_routes(probe_rou, plan, profiles_doc)
        rou_src = scen_dir.parent / "routes" / f"{scenario}.rou.xml"
        proc = _run_scenario_with_probes(
            scenario,
            probe_rou,
            scen_out,
            rou_src,
            net_path,
            begin=0,
            end=3600,
            seed=seed,
        )
        tripinfo = scen_out / f"probe_{scenario}_tripinfo.xml"
        battery = scen_out / f"probe_{scenario}_battery.xml"
        trip_rows = parse_tripinfo_rows(tripinfo)
        batt = parse_battery_totals(battery)
        by_id = {r["id"]: r for r in trip_rows}
        for trip in plan:
            vid = trip["probe_id"]
            tr = by_id.get(vid, {})
            km = float(tr.get("routeLength", float("nan"))) / 1000.0
            hours = float(tr.get("duration", float("nan"))) / 3600.0
            measured = tr.get("probe_energy_kwh")
            if measured is None:
                measured = batt.get(vid)
            all_rows.append(
                {
                    "geom_id": trip["geom_id"],
                    "probe_id": vid,
                    "scenario": scenario,
                    "departure_s": DEPARTURE_S,
                    "profile": PROFILE,
                    "origin_edge": trip["origin_edge"],
                    "dest_edge": trip["dest_edge"],
                    "n_edges": len(trip["edges"]),
                    "distance_km": km,
                    "duration_s": tr.get("duration"),
                    "duration_hours": hours,
                    "probe_energy_kwh": measured,
                    "teleported": tr.get("teleported"),
                    "completed": vid in by_id and tr.get("duration") is not None,
                    "returncode": proc.returncode,
                }
            )
        runs[scenario] = {
            "returncode": proc.returncode,
            "n_probes": len(plan),
            "stdout_tail": (proc.stdout or "")[-1500:],
            "stderr_tail": (proc.stderr or "")[-1500:],
        }

    df = pd.DataFrame(all_rows)
    df.to_csv(out / "paired_probe_results.csv", index=False)

    # Paired contrasts: same geom_id across regimes
    contrasts: list[dict[str, Any]] = []
    for gid, g in df.groupby("geom_id"):
        piv_e = g.set_index("scenario")["probe_energy_kwh"]
        piv_t = g.set_index("scenario")["duration_s"]
        if not all(s in piv_e.index for s in SCENARIOS):
            continue
        e_vals = [float(piv_e[s]) for s in SCENARIOS if pd.notna(piv_e[s])]
        t_vals = [float(piv_t[s]) for s in SCENARIOS if pd.notna(piv_t[s])]
        if len(e_vals) < 2:
            continue
        contrasts.append(
            {
                "geom_id": gid,
                "energy_min_kwh": min(e_vals),
                "energy_max_kwh": max(e_vals),
                "energy_spread_kwh": max(e_vals) - min(e_vals),
                "duration_min_s": min(t_vals) if t_vals else float("nan"),
                "duration_max_s": max(t_vals) if t_vals else float("nan"),
                "duration_spread_s": (max(t_vals) - min(t_vals)) if t_vals else float("nan"),
                "n_regimes": len(e_vals),
                "all_completed": bool(g["completed"].all()),
            }
        )
    cdf = pd.DataFrame(contrasts)
    cdf.to_csv(out / "paired_contrasts.csv", index=False)

    med_e = float(cdf["energy_spread_kwh"].median()) if not cdf.empty else float("nan")
    med_t = float(cdf["duration_spread_s"].median()) if not cdf.empty else float("nan")
    if "teleported" in df.columns:
        tele = df["teleported"].where(df["teleported"].notna(), False)
        n_tele = int(tele.astype(bool).sum())
    else:
        n_tele = 0
    n_incomplete = int((~df["completed"]).sum()) if "completed" in df.columns else 0

    result = {
        "status": "ok" if all(r.get("returncode") == 0 for r in runs.values()) else "partial",
        "n_geometries": len(geoms),
        "n_rows": len(df),
        "n_paired_contrasts": int(len(cdf)),
        "median_abs_between_regime_energy_kwh": med_e,
        "median_between_regime_duration_s": med_t,
        "n_teleported_rows": n_tele,
        "n_incomplete_rows": n_incomplete,
        "g4_energy_threshold_kwh": 0.2,
        "energy_signal_meets_g4_threshold": bool(med_e >= 0.2) if pd.notna(med_e) else False,
        "note": (
            "Supporting validation only. Fixed free-flow shortest-path geometries replayed "
            "under each regime background. Does not fit surrogate or chase gates."
        ),
        "scenarios": runs,
        "results_csv": str(out / "paired_probe_results.csv"),
        "contrasts_csv": str(out / "paired_contrasts.csv"),
    }
    atomic_write_json(summary_path, result)
    return result
