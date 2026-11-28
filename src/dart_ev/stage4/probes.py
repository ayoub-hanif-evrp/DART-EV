"""Matched B1/B3 policy SUMO probes for Stage 4 microscopic validation."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_battery_totals, parse_tripinfo_rows
from dart_ev.energy.probes import _run_scenario_with_probes, _write_probe_routes
from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


def _cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))


def _freeze() -> dict[str, Any]:
    return json.loads((project_root() / "results" / "stage4" / "freeze.json").read_text(encoding="utf-8"))


def run_matched_policy_probes(
    *,
    force: bool = False,
    panel: str = "development",
) -> dict[str, Any]:
    """Freeze-selected destinations × regimes × departure; B1/B3 primary+secondary paths."""
    cfg = _cfg()
    freeze = _freeze()
    out = project_root() / "results" / "stage4" / "probes" / panel
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "probe_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    paths_csv = project_root() / "results" / "stage4" / (
        "development_paths.csv" if panel == "development" else f"{panel}_paths.csv"
    )
    cases_csv = project_root() / "results" / "stage4" / (
        "development_cases.csv" if panel == "development" else f"{panel}_cases.csv"
    )
    if not paths_csv.is_file():
        return {"status": "blocked", "reason": f"missing {paths_csv}"}

    dep = int(cfg["cohort"]["probe_departure_s"])
    if panel == "development":
        dests = set(freeze["probe_destinations_dev"])
        scenarios = list(cfg["cohort"]["scenarios_development"])
    else:
        dests = set(freeze["spatial_holdout_destinations"][: int(cfg["cohort"]["probe_holdout_n_destinations"])])
        if not dests:
            dests = set(freeze["primary_destinations"][:8])  # temporal panel fallback
            scenarios = list(cfg["cohort"]["scenarios_holdout"])
            panel_note = "temporal_fallback_insufficient_spatial"
        else:
            scenarios = list(cfg["cohort"]["scenarios_holdout"])
            panel_note = "spatial_or_joint"
    panel_note = locals().get("panel_note", "development_geohash_spread")

    pdf = pd.read_csv(paths_csv)
    pdf = pdf[
        (pdf["dest_edge"].astype(str).isin(dests))
        & (pdf["departure_s"] == dep)
        & (pdf["policy"].isin(["B1", "B3"]))
        & (pdf["k"] == 2)
        & (pdf["scenario"].isin(scenarios))
    ].copy()

    # Deduplicate identical routes
    trips: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for _, r in pdf.iterrows():
        edges = str(r["edges"]).split()
        key = (r["scenario"], r["dest_edge"], r["site_id"], r["path_hash"], dep)
        if key in seen:
            continue
        seen.add(key)
        trips.append(
            {
                "probe_id": f"{r['policy']}_{r['role']}_{r['dest_edge']}_{r['scenario']}_{r['site_id']}".replace("/", "_")[:80],
                "scenario": r["scenario"],
                "departure_s": dep,
                "profile": cfg["vehicle"]["primary_profile"],
                "origin_edge": str(r["dest_edge"]),
                "dest_edge": str(r.get("site_id")),
                "edges": edges,
                "policy": r["policy"],
                "role": r["role"],
                "site_id": r["site_id"],
                "case_dest": str(r["dest_edge"]),
                "path_hash": r["path_hash"],
                "pred_time_s": r["pred_time_s"],
                "seq_time_s": r["seq_time_s"],
            }
        )

    atomic_write_json(out / "probe_plan.json", {"n": len(trips), "panel": panel, "note": panel_note, "trips": trips})

    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO not available"}

    profiles_doc = load_profiles()
    net_path = load_net_path()
    scen_dir = _scenario_dir()
    all_rows: list[dict[str, Any]] = []
    runs: dict[str, Any] = {}

    by_sc: dict[str, list] = {}
    for t in trips:
        by_sc.setdefault(t["scenario"], []).append(t)

    for scenario, plan in by_sc.items():
        scen_out = out / scenario
        scen_out.mkdir(parents=True, exist_ok=True)
        # Batch in chunks of 8 to limit probe interference
        chunk_rows = []
        for i in range(0, len(plan), 8):
            chunk = plan[i : i + 8]
            probe_rou = scen_out / f"probes_{i}.rou.xml"
            _write_probe_routes(probe_rou, chunk, profiles_doc)
            # Prefer stage4 drainage derived config routes; background from official routes
            rou_src = scen_dir.parent / "routes" / f"{scenario}.rou.xml"
            proc = _run_scenario_with_probes(
                scenario,
                probe_rou,
                scen_out,
                rou_src,
                net_path,
                begin=0,
                end=int(cfg["simulation"]["total_horizon_s"]),
                seed=int(cfg["seed"]),
            )
            # tripinfo written as probe_{scenario}_tripinfo.xml by helper — rename per chunk
            tripinfo = scen_out / f"probe_{scenario}_tripinfo.xml"
            battery = scen_out / f"probe_{scenario}_battery.xml"
            # move to chunk-specific to avoid overwrite
            tip_chunk = scen_out / f"probe_{scenario}_tripinfo_{i}.xml"
            bat_chunk = scen_out / f"probe_{scenario}_battery_{i}.xml"
            if tripinfo.is_file():
                tripinfo.replace(tip_chunk)
            if battery.is_file():
                battery.replace(bat_chunk)
            trip_rows = parse_tripinfo_rows(tip_chunk) if tip_chunk.is_file() else []
            batt = parse_battery_totals(bat_chunk) if bat_chunk.is_file() else {}
            by_id = {r["id"]: r for r in trip_rows}
            for trip in chunk:
                vid = trip["probe_id"]
                tr = by_id.get(vid, {})
                measured = tr.get("probe_energy_kwh")
                if measured is None:
                    measured = batt.get(vid)
                chunk_rows.append(
                    {
                        **{k: trip[k] for k in (
                            "probe_id", "scenario", "departure_s", "profile", "policy", "role",
                            "site_id", "case_dest", "path_hash", "pred_time_s", "seq_time_s",
                        )},
                        "distance_km": float(tr.get("routeLength", float("nan"))) / 1000.0,
                        "duration_s": tr.get("duration"),
                        "depart_actual": tr.get("depart"),
                        "arrival_actual": tr.get("arrival"),
                        "teleported": tr.get("teleported"),
                        "probe_energy_kwh": measured,
                        "completed": vid in by_id and tr.get("duration") is not None,
                        "returncode": proc.returncode,
                        "chunk": i,
                    }
                )
            runs[f"{scenario}_chunk{i}"] = {"returncode": proc.returncode, "n": len(chunk)}
        all_rows.extend(chunk_rows)

    rdf = pd.DataFrame(all_rows)
    rdf.to_csv(out / "probe_results.csv", index=False)

    # Pair B1 vs B3 worst fixed-pair (max of primary+secondary durations) per case_dest×scenario
    contrasts = []
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    for (dest, sc), g in rdf.groupby(["case_dest", "scenario"]):
        def worst(pol: str) -> float:
            sub = g[g["policy"] == pol]
            if sub.empty:
                return float("nan")
            # need both roles if present
            durs = []
            for role in ("primary", "secondary"):
                rr = sub[sub["role"] == role]
                if not rr.empty and rr.iloc[0]["completed"]:
                    durs.append(float(rr.iloc[0]["duration_s"]))
            return float(max(durs)) if len(durs) == 2 else (float(durs[0]) if len(durs) == 1 else float("nan"))

        t1 = worst("B1")
        t3 = worst("B3")
        if t1 == t1 and t3 == t3:
            contrasts.append(
                {
                    "case_dest": dest,
                    "scenario": sc,
                    "B1_worst_s": t1,
                    "B3_worst_s": t3,
                    "delta_B1_minus_B3": t1 - t3,
                    "B1_success_15": t1 <= deadline,
                    "B3_success_15": t3 <= deadline,
                }
            )
    cdf = pd.DataFrame(contrasts)
    cdf.to_csv(out / "probe_contrasts.csv", index=False)

    n_planned = len(trips)
    n_completed = int(rdf["completed"].sum()) if not rdf.empty else 0
    med = float(cdf["delta_B1_minus_B3"].median()) if not cdf.empty else float("nan")
    mean = float(cdf["delta_B1_minus_B3"].mean()) if not cdf.empty else float("nan")
    wins = int((cdf["delta_B1_minus_B3"] > 0).sum()) if not cdf.empty else 0
    ties = int((cdf["delta_B1_minus_B3"] == 0).sum()) if not cdf.empty else 0
    losses = int((cdf["delta_B1_minus_B3"] < 0).sum()) if not cdf.empty else 0
    succ_pp = 0.0
    if not cdf.empty:
        succ_pp = (float(cdf["B3_success_15"].mean()) - float(cdf["B1_success_15"].mean())) * 100

    # Sign agreement with sequential replay
    sign_agree = None
    if cases_csv.is_file() and not cdf.empty:
        cases = pd.read_csv(cases_csv)
        agrees = []
        for _, row in cdf.iterrows():
            m = cases[
                (cases["dest_edge"].astype(str) == str(row["case_dest"]))
                & (cases["scenario"] == row["scenario"])
                & (cases["departure_s"] == dep)
                & (cases["k"] == 2)
            ]
            b1 = m[m["policy"] == "B1"]
            b3 = m[m["policy"] == "B3"]
            if b1.empty or b3.empty:
                continue
            d_model = float(b1.iloc[0]["fixed_pair_worst_s"]) - float(b3.iloc[0]["fixed_pair_worst_s"])
            d_probe = float(row["delta_B1_minus_B3"])
            if d_model == 0 and d_probe == 0:
                agrees.append(True)
            elif d_model == 0 or d_probe == 0:
                agrees.append(False)
            else:
                agrees.append((d_model > 0) == (d_probe > 0))
        sign_agree = float(sum(agrees) / len(agrees)) if agrees else None

    result = {
        "status": "ok" if all(r.get("returncode", 1) == 0 for r in runs.values()) else "partial",
        "panel": panel,
        "panel_note": panel_note,
        "n_planned_trips": n_planned,
        "n_completed_trips": n_completed,
        "completion_fraction": n_completed / n_planned if n_planned else 0.0,
        "n_contrasts": int(len(cdf)),
        "median_B1_minus_B3_worst_s": med,
        "mean_B1_minus_B3_worst_s": mean,
        "wins_ties_losses": [wins, ties, losses],
        "deadline_success_pp_B3_minus_B1": succ_pp,
        "sign_agreement_with_sequential": sign_agree,
        "runs": runs,
    }
    atomic_write_json(summary_path, result)
    return result
