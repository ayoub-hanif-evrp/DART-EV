"""Parallel isolated probe runner (one SUMO process per unique trip)."""
from __future__ import annotations

import json
import logging
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_battery_totals, parse_tripinfo_rows
from dart_ev.energy.probes import _run_scenario_with_probes, _write_probe_routes
from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.stage5.assignment_map import build_assignment_table, dedupe_executions, join_outcomes_to_roles
from dart_ev.stage5.endpoints import sumo_route_edges
from dart_ev.stage5.teleport_audit import audit_tripinfo_row
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def _one_probe(args: dict[str, Any]) -> dict[str, Any]:
    """Worker: simulate a single probe against background demand."""
    os.environ.setdefault("SUMO_HOME", args["sumo_home"])
    trip = args["trip"]
    scenario = trip["scenario"]
    out_dir = Path(args["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    profiles = load_profiles()
    net = Path(args["net_path"])
    rou_src = Path(args["rou_src"])
    end_s = int(args["end_s"])
    probe_rou = out_dir / "probe.rou.xml"
    _write_probe_routes(probe_rou, [trip], profiles)
    proc = _run_scenario_with_probes(scenario, probe_rou, out_dir, rou_src, net, 0, end_s, seed=int(trip["seed"]))
    tip = out_dir / f"probe_{scenario}_tripinfo.xml"
    bat = out_dir / f"probe_{scenario}_battery.xml"
    trip_rows = parse_tripinfo_rows(tip) if tip.is_file() else []
    batt = parse_battery_totals(bat) if bat.is_file() else {}
    by_id = {t.get("id"): t for t in trip_rows}
    tr = by_id.get(trip["probe_id"]) or {}
    if not tr:
        # Never fall back to an arbitrary background vehicle.
        return {
            "phase": args["phase"],
            "probe_id": trip["probe_id"],
            "seed": trip["seed"],
            "scenario": scenario,
            "requested_dep_s": trip["departure_s"],
            "execution_key": trip["execution_key"],
            "path_hash": trip["path_hash"],
            "origin_edge": trip["origin_edge"],
            "duration_s": None,
            "depart_actual": None,
            "arrival_actual": None,
            "insertion_delay_s": None,
            "request_to_arrival_s": None,
            "teleported": None,
            "teleport_invalid": True,
            "probe_energy_kwh": None,
            "route_length_m": None,
            "completed": False,
            "returncode": proc.returncode,
            "chunk": 0,
            "error": "probe_id_missing_in_tripinfo",
            "n_tripinfo_rows": len(trip_rows),
        }
    attrs = {k: str(v) for k, v in tr.items() if v is not None}
    tele = audit_tripinfo_row(attrs, is_probe=True)
    vap = attrs.get("vaporized", "")
    teleported = None if tele.teleport_count is None else tele.teleport_count > 0
    if vap not in ("", "None", "nan"):
        teleported = True
    invalid = teleported is not False or proc.returncode != 0
    dur = tr.get("duration")
    dep_act = tr.get("depart")
    arr = tr.get("arrival")
    delay = float(dep_act) - float(trip["departure_s"]) if dep_act is not None else None
    req_arr = float(arr) - float(trip["departure_s"]) if arr is not None else None
    return {
        "phase": args["phase"],
        "probe_id": trip["probe_id"],
        "seed": trip["seed"],
        "scenario": scenario,
        "requested_dep_s": trip["departure_s"],
        "execution_key": trip["execution_key"],
        "path_hash": trip["path_hash"],
        "origin_edge": trip["origin_edge"],
        "duration_s": dur,
        "depart_actual": dep_act,
        "arrival_actual": arr,
        "insertion_delay_s": delay,
        "request_to_arrival_s": req_arr,
        "teleported": teleported,
        "teleport_invalid": invalid,
        "probe_energy_kwh": batt.get(trip["probe_id"], tr.get("probe_energy_kwh")),
        "route_length_m": tr.get("routeLength"),
        "completed": bool(trip_rows) and dur is not None and not invalid,
        "returncode": proc.returncode,
        "chunk": 0,
    }


def run_parallel_isolated_probes(phase: str, *, workers: int = 4, force: bool = False) -> dict[str, Any]:
    root = project_root()
    out = root / "results" / "stage5" / phase
    summary_path = out / "probe_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))
    pred_manifest = out / "predictions" / "predictions_manifest.json"
    if not pred_manifest.is_file():
        return {"status": "blocked", "reason": "predictions_not_frozen"}
    cfg = yaml.safe_load((root / "configs" / "stage5.yaml").read_text(encoding="utf-8"))
    paths_csv = out / "paths.csv"
    pdf = pd.read_csv(paths_csv)
    assign = build_assignment_table(
        pdf.to_dict(orient="records"),
        experiment_version="stage5-v2",
        default_profile=cfg["vehicle"]["primary_profile"],
    )
    uniq, assign = dedupe_executions(assign)
    if sumo_binary("sumo") is None:
        return {"status": "blocked", "reason": "SUMO missing"}

    scen_dir = _scenario_dir()
    net = str(load_net_path())
    end_s = int(cfg["simulation"]["total_horizon_s"])
    sumo_home = os.environ.get("SUMO_HOME", r"C:\Program Files (x86)\SUMO")
    probe_root = out / "probes_isolated"
    probe_root.mkdir(parents=True, exist_ok=True)

    jobs = []
    for _, r in uniq.iterrows():
        edges_cont = str(r.get("edges", "")).split() if pd.notna(r.get("edges")) else []
        origin = str(r["origin_edge"])
        route = sumo_route_edges(origin, edges_cont)
        if not route:
            continue
        seed = int(r["seed"])
        scenario = r["scenario"]
        ph = str(r.get("path_hash") or "nop")[:10]
        pid = f"s{seed}_{scenario}_{ph}_{int(r['requested_dep_s'])}".replace("-", "m")[:80]
        trip = {
            "probe_id": pid,
            "scenario": scenario,
            "departure_s": int(r["requested_dep_s"]),
            "profile": cfg["vehicle"]["primary_profile"],
            "origin_edge": origin,
            "dest_edge": str(r.get("arrival_edge") or ""),
            "edges": route,
            "execution_key": r["execution_key"],
            "path_hash": r["path_hash"],
            "seed": seed,
        }
        jobs.append(
            {
                "trip": trip,
                "out_dir": str(probe_root / f"seed_{seed}" / scenario / pid),
                "net_path": net,
                "rou_src": str(scen_dir.parent / "routes" / f"{scenario}.rou.xml"),
                "end_s": end_s,
                "sumo_home": sumo_home,
                "phase": phase,
            }
        )

    rows: list[dict[str, Any]] = []
    done_marker = probe_root / "_completed_ids.json"
    done_ids = set(json.loads(done_marker.read_text(encoding="utf-8"))) if done_marker.is_file() else set()
    pending = [j for j in jobs if j["trip"]["probe_id"] not in done_ids]
    # Reload already completed
    for j in jobs:
        pid = j["trip"]["probe_id"]
        if pid in done_ids:
            res_path = Path(j["out_dir"]) / "result.json"
            if res_path.is_file():
                rows.append(json.loads(res_path.read_text(encoding="utf-8")))

    logger.info("parallel probes phase=%s total=%d pending=%d workers=%d", phase, len(jobs), len(pending), workers)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_one_probe, j): j for j in pending}
        for fut in as_completed(futs):
            j = futs[fut]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {
                    "phase": phase,
                    "probe_id": j["trip"]["probe_id"],
                    "seed": j["trip"]["seed"],
                    "scenario": j["trip"]["scenario"],
                    "execution_key": j["trip"]["execution_key"],
                    "completed": False,
                    "error": str(e),
                }
            rows.append(res)
            Path(j["out_dir"]).mkdir(parents=True, exist_ok=True)
            (Path(j["out_dir"]) / "result.json").write_text(json.dumps(res), encoding="utf-8")
            done_ids.add(j["trip"]["probe_id"])
            if len(done_ids) % 25 == 0:
                done_marker.write_text(json.dumps(sorted(done_ids)), encoding="utf-8")
                logger.info("progress %d/%d", len(done_ids), len(jobs))
    done_marker.write_text(json.dumps(sorted(done_ids)), encoding="utf-8")

    rdf = pd.DataFrame(rows)
    rdf.to_csv(out / "probe_results.csv", index=False)
    joined = join_outcomes_to_roles(assign, rdf)
    joined.to_csv(out / "role_outcomes.csv", index=False)
    from dart_ev.stage5.campaign import _policy_contrasts

    contrasts = _policy_contrasts(joined, cfg)
    contrasts.to_csv(out / "policy_contrasts.csv", index=False)
    n_planned = len(assign)
    n_complete = int(joined["completed"].fillna(False).sum()) if "completed" in joined.columns else 0
    summary = {
        "status": "ok",
        "phase": phase,
        "mode": "isolated_parallel",
        "workers": workers,
        "n_unique_probes": len(rdf),
        "n_role_assignments": n_planned,
        "n_role_completed": n_complete,
        "completion_fraction_roles": n_complete / n_planned if n_planned else 0.0,
        "predictions_sha256": json.loads(pred_manifest.read_text(encoding="utf-8")).get("sha256"),
        "interference_note": "isolated runs after material batched interference",
    }
    atomic_write_json(summary_path, summary)
    return summary


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("--phase", required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    print(json.dumps(run_parallel_isolated_probes(args.phase, workers=args.workers, force=args.force), indent=2))
