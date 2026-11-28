"""Labeled diagnostic SUMO probes for largest Stage-03 extreme estimates (≥6 cases)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_battery_totals, parse_tripinfo_rows
from dart_ev.energy.probes import _run_scenario_with_probes, _write_probe_routes
from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def run_extreme_diagnostic_probes(*, force: bool = False, n_cases: int = 6) -> dict[str, Any]:
    cfg = yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))
    out = project_root() / "results" / "stage4" / "probes" / "extreme_diagnostic"
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "extreme_probe_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    s3 = pd.read_csv(project_root() / "results" / "stage3" / "primary_cases.csv")
    s3 = s3[(s3["policy"].isin(["B1", "B3"])) & (s3["k"] == 2)].copy()
    s3["w"] = s3["worst_single_site_loss_s"].replace([np.inf, -np.inf], np.nan)
    # Distinct destinations among largest extremes (predeclared diagnostic, labeled)
    ranked = s3.dropna(subset=["w"]).sort_values("w", ascending=False)
    picked: list[dict[str, Any]] = []
    seen_dest: set[str] = set()
    for _, r in ranked.iterrows():
        d = str(r["dest_edge"])
        if d in seen_dest:
            continue
        seen_dest.add(d)
        picked.append(
            {
                "dest_edge": d,
                "scenario": str(r["scenario"]),
                "departure_s": int(r["departure_s"]),
                "stage3_worst_s": float(r["w"]),
                "stage3_policy_example": str(r["policy"]),
            }
        )
        if len(picked) >= n_cases:
            break

    paths = pd.read_csv(project_root() / "results" / "stage4" / "development_paths.csv")
    trips: list[dict[str, Any]] = []
    for case in picked:
        sub = paths[
            (paths["dest_edge"].astype(str) == case["dest_edge"])
            & (paths["scenario"] == case["scenario"])
            & (paths["departure_s"] == case["departure_s"])
            & (paths["policy"].isin(["B1", "B3"]))
            & (paths["k"] == 2)
        ]
        for _, pr in sub.iterrows():
            edges = str(pr["edges"]).split()
            if not edges:
                continue
            trips.append(
                {
                    "probe_id": f"ext_{pr['policy']}_{pr['role']}_{case['dest_edge']}_{case['scenario']}"[:90].replace("/", "_"),
                    "scenario": case["scenario"],
                    "departure_s": case["departure_s"],
                    "profile": cfg["vehicle"]["primary_profile"],
                    "origin_edge": case["dest_edge"],
                    "dest_edge": str(pr.get("site_id")),
                    "edges": edges,
                    "policy": pr["policy"],
                    "role": pr["role"],
                    "site_id": pr["site_id"],
                    "case_dest": case["dest_edge"],
                    "stage3_worst_s": case["stage3_worst_s"],
                    "seq_time_s": pr.get("seq_time_s"),
                    "pred_time_s": pr.get("pred_time_s"),
                }
            )

    atomic_write_json(out / "extreme_probe_plan.json", {"n_cases": len(picked), "cases": picked, "n_trips": len(trips), "label": "diagnostic_not_primary_panel"})

    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO missing"}

    profiles_doc = load_profiles()
    net_path = load_net_path()
    scen_dir = _scenario_dir()
    all_rows: list[dict[str, Any]] = []
    by_sc: dict[str, list] = {}
    for t in trips:
        by_sc.setdefault(t["scenario"], []).append(t)

    for scenario, plan in by_sc.items():
        scen_out = out / scenario
        scen_out.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(plan), 6):
            chunk = plan[i : i + 6]
            probe_rou = scen_out / f"probes_{i}.rou.xml"
            _write_probe_routes(probe_rou, chunk, profiles_doc)
            rou_src = scen_dir.parent / "routes" / f"{scenario}.rou.xml"
            proc = _run_scenario_with_probes(
                scenario, probe_rou, scen_out, rou_src, net_path, begin=0,
                end=int(cfg["simulation"]["total_horizon_s"]), seed=int(cfg["seed"]),
            )
            tip = scen_out / f"probe_{scenario}_tripinfo.xml"
            bat = scen_out / f"probe_{scenario}_battery.xml"
            tip_c = scen_out / f"tripinfo_{i}.xml"
            bat_c = scen_out / f"battery_{i}.xml"
            if tip.is_file():
                tip.replace(tip_c)
            if bat.is_file():
                bat.replace(bat_c)
            by_id = {r["id"]: r for r in parse_tripinfo_rows(tip_c)}
            batt = parse_battery_totals(bat_c)
            for trip in chunk:
                tr = by_id.get(trip["probe_id"], {})
                measured = tr.get("probe_energy_kwh", batt.get(trip["probe_id"]))
                all_rows.append(
                    {
                        **{k: trip[k] for k in ("probe_id", "scenario", "departure_s", "policy", "role", "site_id", "case_dest", "stage3_worst_s", "seq_time_s", "pred_time_s")},
                        "duration_s": tr.get("duration"),
                        "completed": trip["probe_id"] in by_id and tr.get("duration") is not None,
                        "teleported": tr.get("teleported"),
                        "probe_energy_kwh": measured,
                        "returncode": proc.returncode,
                    }
                )

    rdf = pd.DataFrame(all_rows)
    rdf.to_csv(out / "extreme_probe_results.csv", index=False)

    # Compare SUMO duration vs Stage3 extreme and Stage4 sequential
    contrasts = []
    for (dest, sc), g in rdf.groupby(["case_dest", "scenario"]):
        for pol in ("B1", "B3"):
            sub = g[g["policy"] == pol]
            durs = [float(x) for x in sub.loc[sub["completed"], "duration_s"].tolist()]
            if not durs:
                continue
            contrasts.append(
                {
                    "case_dest": dest,
                    "scenario": sc,
                    "policy": pol,
                    "sumo_max_alt_s": max(durs),
                    "stage3_worst_s": float(sub.iloc[0]["stage3_worst_s"]),
                    "seq_max_s": float(pd.to_numeric(sub["seq_time_s"], errors="coerce").max()),
                }
            )
    cdf = pd.DataFrame(contrasts)
    cdf.to_csv(out / "extreme_probe_contrasts.csv", index=False)

    result = {
        "status": "ok",
        "label": "diagnostic_extreme_panel_not_primary",
        "n_cases": len(picked),
        "n_trips": len(rdf),
        "n_completed": int(rdf["completed"].sum()) if not rdf.empty else 0,
        "completion_fraction": float(rdf["completed"].mean()) if not rdf.empty else 0.0,
        "median_sumo_max_s": float(cdf["sumo_max_alt_s"].median()) if not cdf.empty else None,
        "median_stage3_worst_s": float(cdf["stage3_worst_s"].median()) if not cdf.empty else None,
        "median_seq_max_s": float(cdf["seq_max_s"].replace([np.inf, -np.inf], np.nan).median()) if not cdf.empty else None,
        "note": "Explains Stage3 >2h estimates; not mixed into primary Gate M panel.",
        "cases": picked,
    }
    atomic_write_json(summary_path, result)
    return result
