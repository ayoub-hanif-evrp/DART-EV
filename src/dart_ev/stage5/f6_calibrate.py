"""Grid-search F6 (lambda, theta) on calibration routes; never reads test outcomes."""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.network.graph import build_passenger_graph, load_net_path
from dart_ev.paths import project_root
from dart_ev.stage5.estimators import EstimatorId, F5Field, estimate_path
from dart_ev.stage5.f5_train import run_train_f5
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import stable_json_hash

from dart_ev.traffic.costs import EdgeCostModel

logger = logging.getLogger(__name__)

FORBIDDEN_PREFIXES = (
    "results/stage5/primary_test",
    "results/stage5/spatial_test",
    "results/stage5/final_evaluation",
)


def load_stage5_config() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage5.yaml").read_text(encoding="utf-8"))


def _assert_no_test_outcomes(paths: list[Path]) -> None:
    root = project_root()
    for p in paths:
        rel = p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p)
        for forbidden in FORBIDDEN_PREFIXES:
            if rel.startswith(forbidden) and "outcome" in rel.lower():
                raise RuntimeError(f"refusing test outcome path: {rel}")


def _default_tie_distance(lam: float, th: float, lam0: float, th0: float) -> float:
    return (math.log(lam / lam0)) ** 2 + (math.log(th / th0)) ** 2


def _destination_balanced_mae(
    rows: list[dict[str, Any]],
) -> float:
    by_dest: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if not math.isfinite(r.get("abs_error_s", float("nan"))):
            continue
        by_dest[str(r["dest_edge"])].append(float(r["abs_error_s"]))
    if not by_dest:
        return float("inf")
    dest_maes = [float(np.mean(v)) for v in by_dest.values()]
    return float(np.mean(dest_maes))


def _load_calibration_labels(cal_dir: Path) -> tuple[pd.DataFrame | None, str | None]:
    for name in ("calibration_labels.csv", "calibration_routes.csv"):
        p = cal_dir / name
        if p.is_file():
            return pd.read_csv(p), None
    return None, f"missing calibration labels under {cal_dir}"


def _load_calibration_cost(scenario: str, seed: int, cfg: dict[str, Any]) -> EdgeCostModel | None:
    from dart_ev.stage5.backgrounds import phase_out_dir
    from dart_ev.stage5.cost_bins import load_stage5_cost_model

    phase = "calibration"
    edgedata = phase_out_dir(phase, seed, scenario) / f"{scenario}_edgedata.xml"
    if not edgedata.is_file():
        return None
    graph = build_passenger_graph(load_net_path())
    return load_stage5_cost_model(graph, phase, seed, scenario, cfg=cfg)


def run_calibrate_f6(*, write_locked: bool = True, force: bool = False) -> dict[str, Any]:
    """Calibrate F6; writes f6_locked.json only when this function is invoked with write_locked."""
    cfg = load_stage5_config()
    est = cfg.get("estimators", {})
    cal_seed = int(cfg.get("seeds", {}).get("estimator_calibration", 20261213))
    cal_dir = project_root() / "results" / "stage5" / "calibration"
    out_dir = cal_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    locked_path = out_dir / "f6_locked.json"

    if locked_path.is_file() and not force:
        return json.loads(locked_path.read_text(encoding="utf-8"))

    labels, err = _load_calibration_labels(cal_dir)
    if labels is None:
        payload = {
            "status": "blocked",
            "reason": err,
            "default_lambda_veh_s": est.get("F6_default_lambda_veh_s", 50),
            "default_theta_s": est.get("F6_default_theta_s", 180),
            "calibrated": False,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
        }
        if write_locked:
            atomic_write_json(locked_path, payload)
        return payload

    _assert_no_test_outcomes([cal_dir / "calibration_labels.csv", cal_dir / "calibration_routes.csv"])

    f5_path = project_root() / "results" / "stage5" / "training" / "f5_field" / "f5_field.json"
    if not f5_path.is_file():
        train_res = run_train_f5(force=False)
        if train_res.get("status") != "ok":
            payload = {
                "status": "blocked",
                "reason": "F5 field missing; training outputs required",
                "f5_train": train_res,
                "calibrated": False,
                "generated_utc": datetime.now(timezone.utc).isoformat(),
            }
            if write_locked:
                atomic_write_json(locked_path, payload)
            return payload
    f5 = F5Field.load(f5_path)
    graph = build_passenger_graph(load_net_path())

    lam_grid = [float(x) for x in est.get("F6_lambda_grid", [25, 50, 100, 200])]
    th_grid = [float(x) for x in est.get("F6_theta_grid", [60, 180, 300])]
    lam0 = float(est.get("F6_default_lambda_veh_s", 50))
    th0 = float(est.get("F6_default_theta_s", 180))
    min_complete = float(est.get("F6_calibration_min_complete_fraction", 0.80))

    eval_rows: list[dict[str, Any]] = []
    grid_objectives: list[dict[str, Any]] = []
    cost_cache: dict[str, EdgeCostModel | None] = {}
    for scenario in sorted(set(str(x) for x in labels.get("scenario", []).tolist())):
        cost_cache[scenario] = _load_calibration_cost(scenario, cal_seed, cfg)

    label_rows: list[dict[str, Any]] = []
    for _, row in labels.iterrows():
        scenario = str(row.get("scenario", "normal"))
        cost = cost_cache.get(scenario)
        if cost is None:
            continue
        edges = str(row.get("edges", row.get("route_edges", ""))).split()
        if not edges:
            continue
        actual = float(row.get("duration_s", row.get("actual_in_motion_s", float("nan"))))
        if not math.isfinite(actual):
            continue
        label_rows.append(
            {
                "scenario": scenario,
                "cost": cost,
                "edges": edges,
                "t0": float(row.get("departure_s", row.get("t0", 0))),
                "dest_edge": str(row.get("dest_edge", row.get("case_dest", ""))),
                "actual": actual,
                "origin": str(row.get("origin_edge")) if pd.notna(row.get("origin_edge")) else None,
            }
        )

    for lam in lam_grid:
        for th in th_grid:
            err_rows: list[dict[str, Any]] = []
            for item in label_rows:
                pred = estimate_path(
                    EstimatorId.F6,
                    graph=graph,
                    cost=item["cost"],
                    edges=item["edges"],
                    t0=item["t0"],
                    regime=item["scenario"],
                    origin_edge=item["origin"],
                    f5_field=f5,
                    cfg=cfg,
                    f6_lambda=lam,
                    f6_theta=th,
                )
                if pred.status != "ok" or not math.isfinite(pred.total_time_s):
                    continue
                err_rows.append(
                    {
                        "dest_edge": item["dest_edge"],
                        "abs_error_s": abs(pred.total_time_s - item["actual"]),
                        "lambda": lam,
                        "theta": th,
                    }
                )
            mae = _destination_balanced_mae(err_rows)
            grid_objectives.append({"lambda_veh_s": lam, "theta_s": th, "dest_balanced_mae_s": mae, "n_rows": len(err_rows)})
            if lam == lam0 and th == th0:
                eval_rows = err_rows

    n_labels = len(labels)
    n_finite = max((g["n_rows"] for g in grid_objectives), default=0)
    complete_frac = n_finite / n_labels if n_labels else 0.0
    calibration_ok = complete_frac >= min_complete

    best = min(grid_objectives, key=lambda g: (g["dest_balanced_mae_s"], _default_tie_distance(g["lambda_veh_s"], g["theta_s"], lam0, th0), g["lambda_veh_s"], g["theta_s"]))
    if not calibration_ok:
        best_lam, best_th = lam0, th0
        calibrated = False
    else:
        best_lam, best_th = best["lambda_veh_s"], best["theta_s"]
        calibrated = True

    payload = {
        "status": "ok" if calibration_ok else "default_fallback",
        "calibrated": calibrated,
        "lambda_veh_s": best_lam,
        "theta_s": best_th,
        "default_lambda_veh_s": lam0,
        "default_theta_s": th0,
        "calibration_complete_fraction": complete_frac,
        "min_complete_fraction_required": min_complete,
        "grid_objectives": grid_objectives,
        "n_calibration_labels": n_labels,
        "n_finite_pairs": n_finite,
        "config_hash": stable_json_hash({"estimators": est, "seed": cal_seed}),
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Frozen only via run_calibrate_f6; never fit on test outcomes.",
    }
    if write_locked:
        atomic_write_json(locked_path, payload)
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(run_calibrate_f6(write_locked=True, force=True), indent=2))