"""Batched vs isolated probe interference check (Prompt 05 §4.1)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_tripinfo_rows
from dart_ev.energy.probes import _run_scenario_with_probes, _write_probe_routes
from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.stage5.endpoints import sumo_route_edges
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def run_interference_check(*, force: bool = False) -> dict[str, Any]:
    """Compare batched vs one-probe-per-run on a frozen 12-case subset."""
    root = project_root()
    out = root / "results" / "stage5" / "diagnostic" / "interference"
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "interference_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    paths = root / "results" / "stage5" / "primary_test" / "unique_executions_planned.csv"
    if not paths.is_file():
        return {"status": "blocked", "reason": "missing primary unique executions"}

    cfg = yaml.safe_load((root / "configs" / "stage5.yaml").read_text(encoding="utf-8"))
    ue = pd.read_csv(paths)
    # Deterministic 12: one per regime×time strata across seeds, spread by dest hash
    ue = ue[ue["seed"] == 20261201].copy()
    picked = []
    for sc in ("normal", "rush_hour", "night"):
        for dep in (900, 1500, 2100):
            sub = ue[(ue["scenario"] == sc) & (ue["requested_dep_s"] == dep)]
            if sub.empty:
                continue
            sub = sub.sort_values("path_hash")
            picked.append(sub.iloc[0])
            if len(picked) >= 12:
                break
        if len(picked) >= 12:
            break
    sample = pd.DataFrame(picked[:12])
    sample.to_csv(out / "interference_sample.csv", index=False)

    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO missing"}
    profiles = load_profiles()
    net = load_net_path()
    scen_dir = _scenario_dir()
    end_s = int(cfg["simulation"]["total_horizon_s"])

    def _trips(df: pd.DataFrame) -> list[dict]:
        trips = []
        for i, r in df.iterrows():
            edges = str(r.get("edges", "")).split() if pd.notna(r.get("edges")) else []
            origin = str(r["origin_edge"])
            route = sumo_route_edges(origin, edges)
            trips.append(
                {
                    "probe_id": f"intf_{i}_{r['path_hash'][:8]}",
                    "scenario": r["scenario"],
                    "departure_s": int(r["requested_dep_s"]),
                    "profile": cfg["vehicle"]["primary_profile"],
                    "edges": route,
                    "path_hash": r["path_hash"],
                    "execution_key": r["execution_key"],
                }
            )
        return trips

    rows = []
    for scenario, g in sample.groupby("scenario"):
        trips = _trips(g)
        rou_src = scen_dir.parent / "routes" / f"{scenario}.rou.xml"
        # batched
        bat_dir = out / "batched" / scenario
        bat_dir.mkdir(parents=True, exist_ok=True)
        rou = bat_dir / "probes.rou.xml"
        _write_probe_routes(rou, trips, profiles)
        seeds = {int(seed) for seed in g["seed"]}
        if len(seeds) != 1:
            raise ValueError("interference branches must share one behavioral seed")
        seed = seeds.pop()
        proc = _run_scenario_with_probes(scenario, rou, bat_dir, rou_src, net, 0, end_s, seed=seed)
        proc.check_returncode()
        tip = bat_dir / f"probe_{scenario}_tripinfo.xml"
        bat = {t["id"]: t for t in parse_tripinfo_rows(tip)} if tip.is_file() else {}
        # isolated
        iso_map = {}
        for j, trip in enumerate(trips):
            iso_dir = out / "isolated" / scenario / f"t{j}"
            iso_dir.mkdir(parents=True, exist_ok=True)
            rou_i = iso_dir / "probes.rou.xml"
            _write_probe_routes(rou_i, [trip], profiles)
            proc = _run_scenario_with_probes(scenario, rou_i, iso_dir, rou_src, net, 0, end_s, seed=seed)
            proc.check_returncode()
            tip_i = iso_dir / f"probe_{scenario}_tripinfo.xml"
            parsed = parse_tripinfo_rows(tip_i) if tip_i.is_file() else []
            matching = [row for row in parsed if row["id"] == trip["probe_id"]]
            if len(matching) != 1:
                raise ValueError(f"expected one isolated row for {trip['probe_id']}")
            iso_map[trip["probe_id"]] = matching[0]
        for trip in trips:
            b = bat.get(trip["probe_id"], {})
            iso = iso_map.get(trip["probe_id"], {})
            bd = b.get("duration")
            id_ = iso.get("duration")
            rows.append(
                {
                    "probe_id": trip["probe_id"],
                    "scenario": scenario,
                    "path_hash": trip["path_hash"],
                    "batched_duration_s": bd,
                    "isolated_duration_s": id_,
                    "abs_diff_s": abs(float(bd) - float(id_)) if bd is not None and id_ is not None else None,
                }
            )

    rdf = pd.DataFrame(rows)
    rdf.to_csv(out / "interference_paired.csv", index=False)
    diffs = rdf["abs_diff_s"].dropna()
    med = float(diffs.median()) if len(diffs) else float("nan")
    material = bool(med > 30) if len(diffs) else None
    summary = {
        "status": "ok",
        "n_pairs": int(len(diffs)),
        "median_abs_duration_diff_s": med,
        "mean_abs_duration_diff_s": float(diffs.mean()) if len(diffs) else None,
        "material_interference_gt_30s_median": material,
        "protocol": "if material, prefer isolated runs for affected stratum; primary campaign used batched chunks of 6",
    }
    atomic_write_json(summary_path, summary)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(run_interference_check(force=True), indent=2))
