"""P2 microscopic alternative-snap replay on 6 frozen geographically diverse cases."""
from __future__ import annotations

import json
import logging
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.accessibility.rcsp import unconstrained_fastest_path
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph, load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.stage5.cost_bins import load_stage5_cost_model
from dart_ev.stage5.critical_soc import _time_fn_for_estimator
from dart_ev.stage5.endpoints import sumo_route_edges
from dart_ev.stage5.estimators import F5Field
from dart_ev.stage5.parallel_probes import _one_probe
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)

SEED = 20261201
DEPARTURE_S = 1500
# Two destinations × three regimes = six geographically diverse cases
DEST_EDGES = ("38785076", "1499524724")
SCENARIOS = ("night", "normal", "rush_hour")


def _baseline_b3_primary(roles: pd.DataFrame, dest: str, scenario: str) -> pd.Series | None:
    sub = roles[
        (roles["seed"] == SEED)
        & (roles["scenario"] == scenario)
        & (roles["departure_s"] == DEPARTURE_S)
        & (roles["dest_edge"].astype(str) == dest)
        & (roles["policy"] == "B3")
        & (roles["role"] == "primary")
    ]
    if sub.empty:
        return None
    return sub.iloc[0]


def run_snap_microscopic(*, workers: int = 4, force: bool = False) -> dict[str, Any]:
    root = project_root()
    out_dir = root / "results" / "stage5" / "diagnostic" / "snap_microscopic"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / "snap_microscopic_summary.json"
    results_csv = out_dir / "snap_microscopic_results.csv"
    if summary_path.is_file() and results_csv.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    cfg = yaml.safe_load((root / "configs" / "stage5.yaml").read_text(encoding="utf-8"))
    roles_path = root / "results" / "stage5" / "primary_test" / "role_outcomes.csv"
    cands_path = root / "results" / "stage5" / "site_snap_candidates.csv"
    if not roles_path.is_file() or not cands_path.is_file():
        return {"status": "blocked", "reason": "missing_primary_roles_or_snap_candidates"}
    if sumo_binary("sumo") is None:
        return {"status": "blocked", "reason": "SUMO missing"}

    roles = pd.read_csv(roles_path)
    cands = pd.read_csv(cands_path)
    cand_by_site = {str(r["site_id"]): r for _, r in cands.iterrows()}
    graph = get_cached_graph()
    energy = EnergyParams(alpha_kwh_per_km=0.117249, p_aux_kw=0.0)
    # F1 routing does not read F5 cells; empty field satisfies the shared helper signature.
    f5 = F5Field()
    profile = cfg["vehicle"]["primary_profile"]
    end_s = int(cfg["simulation"]["total_horizon_s"])
    sumo_home = os.environ.get("SUMO_HOME", r"C:\Program Files (x86)\SUMO")
    net = str(load_net_path())
    scen_dir = _scenario_dir()
    t0 = time.time()

    plan_rows: list[dict[str, Any]] = []
    jobs: list[dict[str, Any]] = []

    for scenario in SCENARIOS:
        cost = load_stage5_cost_model(graph, "primary_test", SEED, scenario, cfg=cfg)
        time_of = _time_fn_for_estimator(
            "F1",
            graph=graph,
            cost=cost,
            f5=f5,
            scenario=scenario,
            t0=float(DEPARTURE_S),
            cfg=cfg,
            trav_idx=None,
            f6_lambda=200.0,
            f6_theta=60.0,
        )

        def energy_of(e: str, _g=graph, _t=time_of) -> float:
            meta = _g.edges[e]
            return energy.alpha_kwh_per_km * (meta.length_m / 1000.0) + energy.p_aux_kw * (_t(e) / 3600.0)

        for dest in DEST_EDGES:
            base = _baseline_b3_primary(roles, dest, scenario)
            if base is None:
                plan_rows.append(
                    {
                        "dest_edge": dest,
                        "scenario": scenario,
                        "status": "missing_baseline_b3_primary",
                    }
                )
                continue
            site_id = str(base["site_id"])
            cand = cand_by_site.get(site_id)
            if cand is None:
                plan_rows.append(
                    {
                        "dest_edge": dest,
                        "scenario": scenario,
                        "site_id": site_id,
                        "status": "no_candidate_row",
                    }
                )
                continue
            alts = [e for e in str(cand.get("alternative_edges") or "").split("|") if e]
            if not alts:
                plan_rows.append(
                    {
                        "dest_edge": dest,
                        "scenario": scenario,
                        "site_id": site_id,
                        "status": "no_alternative_edge",
                    }
                )
                continue
            alt_edge = alts[0]
            pr = unconstrained_fastest_path(graph, dest, alt_edge, time_of=time_of, energy_of=energy_of)
            if pr.status != "ok":
                plan_rows.append(
                    {
                        "dest_edge": dest,
                        "scenario": scenario,
                        "site_id": site_id,
                        "alt_edge": alt_edge,
                        "status": f"path_{pr.status}",
                    }
                )
                continue
            edges_cont = list(pr.edges)
            route = sumo_route_edges(dest, edges_cont)
            ph = hash_edge_sequence(route)
            pid = f"snap_{SEED}_{scenario}_{dest[-6:]}_{alt_edge.replace('-', 'm')}_{DEPARTURE_S}"[:80]
            trip = {
                "probe_id": pid,
                "scenario": scenario,
                "departure_s": DEPARTURE_S,
                "profile": profile,
                "origin_edge": dest,
                "dest_edge": alt_edge,
                "edges": route,
                "execution_key": f"snap|{scenario}|{SEED}|{DEPARTURE_S}|{dest}|{alt_edge}|{ph}",
                "path_hash": ph,
                "seed": SEED,
            }
            job_out = out_dir / "probes" / scenario / pid
            jobs.append(
                {
                    "trip": trip,
                    "out_dir": str(job_out),
                    "net_path": net,
                    "rou_src": str(scen_dir.parent / "routes" / f"{scenario}.rou.xml"),
                    "end_s": end_s,
                    "sumo_home": sumo_home,
                    "phase": "snap_microscopic",
                }
            )
            plan_rows.append(
                {
                    "dest_edge": dest,
                    "scenario": scenario,
                    "site_id": site_id,
                    "baseline_arrival_edge": str(base["arrival_edge"]),
                    "baseline_duration_s": float(base["duration_s"]) if pd.notna(base["duration_s"]) else None,
                    "baseline_request_to_arrival_s": float(base["request_to_arrival_s"])
                    if pd.notna(base.get("request_to_arrival_s"))
                    else None,
                    "alt_edge": alt_edge,
                    "alt_pred_time_s": float(pr.time_s) if math.isfinite(pr.time_s) else None,
                    "probe_id": pid,
                    "path_hash": ph,
                    "status": "planned",
                }
            )

    pd.DataFrame(plan_rows).to_csv(out_dir / "snap_microscopic_plan.csv", index=False)
    logger.info("snap microscopic jobs=%d", len(jobs))

    probe_rows: list[dict[str, Any]] = []
    done_marker = out_dir / "_completed_ids.json"
    done_ids = set(json.loads(done_marker.read_text(encoding="utf-8"))) if done_marker.is_file() and not force else set()
    pending = [j for j in jobs if j["trip"]["probe_id"] not in done_ids]
    for j in jobs:
        pid = j["trip"]["probe_id"]
        if pid in done_ids:
            res_path = Path(j["out_dir"]) / "result.json"
            if res_path.is_file():
                probe_rows.append(json.loads(res_path.read_text(encoding="utf-8")))

    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_one_probe, j): j for j in pending}
        for fut in as_completed(futs):
            j = futs[fut]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {
                    "phase": "snap_microscopic",
                    "probe_id": j["trip"]["probe_id"],
                    "completed": False,
                    "error": str(e),
                }
            Path(j["out_dir"]).mkdir(parents=True, exist_ok=True)
            (Path(j["out_dir"]) / "result.json").write_text(json.dumps(res), encoding="utf-8")
            probe_rows.append(res)
            done_ids.add(j["trip"]["probe_id"])
    done_marker.write_text(json.dumps(sorted(done_ids)), encoding="utf-8")

    probes = pd.DataFrame(probe_rows)
    plan = pd.DataFrame(plan_rows)
    merged = plan.merge(probes, on="probe_id", how="left", suffixes=("", "_probe"))
    if "duration_s" in merged.columns and "baseline_duration_s" in merged.columns:
        merged["delta_duration_s"] = pd.to_numeric(merged["duration_s"], errors="coerce") - pd.to_numeric(
            merged["baseline_duration_s"], errors="coerce"
        )
        merged["delta_request_to_arrival_s"] = pd.to_numeric(
            merged.get("request_to_arrival_s"), errors="coerce"
        ) - pd.to_numeric(merged["baseline_request_to_arrival_s"], errors="coerce")
    merged.to_csv(results_csv, index=False)

    completed = merged[merged.get("completed") == True] if "completed" in merged.columns else merged  # noqa: E712
    deltas = pd.to_numeric(completed.get("delta_duration_s"), errors="coerce").dropna() if not completed.empty else pd.Series(dtype=float)

    summary: dict[str, Any] = {
        "status": "ok",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_s": round(time.time() - t0, 2),
        "seed": SEED,
        "departure_s": DEPARTURE_S,
        "n_cases_planned": int((plan["status"] == "planned").sum()) if "status" in plan.columns else 0,
        "n_jobs": len(jobs),
        "n_completed": int(completed["completed"].sum()) if "completed" in completed.columns else 0,
        "dest_edges": list(DEST_EDGES),
        "scenarios": list(SCENARIOS),
        "median_delta_duration_s": float(deltas.median()) if len(deltas) else None,
        "max_abs_delta_duration_s": float(deltas.abs().max()) if len(deltas) else None,
        "note": (
            "Paired B3-primary baseline (existing primary_test probe) vs F1-routed first alternative "
            "snap edge for the same selected site; six cases = 2 destinations × 3 regimes at t=1500."
        ),
        "outputs": {
            "plan_csv": str((out_dir / "snap_microscopic_plan.csv").relative_to(root)),
            "results_csv": str(results_csv.relative_to(root)),
            "summary_json": str(summary_path.relative_to(root)),
        },
    }
    atomic_write_json(summary_path, summary)

    # Update modeled snap summary pointer
    modeled = root / "results" / "stage5" / "snap_sensitivity_summary.json"
    if modeled.is_file():
        doc = json.loads(modeled.read_text(encoding="utf-8"))
        doc["microscopic_replay"] = "completed"
        doc["microscopic_note"] = summary["note"]
        doc["microscopic_summary"] = str(summary_path.relative_to(root))
        doc["microscopic_median_delta_duration_s"] = summary["median_delta_duration_s"]
        atomic_write_json(modeled, doc)
    return summary


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    print(json.dumps(run_snap_microscopic(workers=args.workers, force=args.force), indent=2))
