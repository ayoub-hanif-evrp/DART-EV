"""Fit and validate energy surrogate against independent SUMO probes."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.energy.model import EnergyParams
from dart_ev.energy.probes import energy_results_dir
from dart_ev.paths import config_path, results_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import stable_json_hash

logger = logging.getLogger(__name__)


def _concordance(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
    if len(y_true) < 2:
        return None
    agree = 0
    total = 0
    for i in range(len(y_true)):
        for j in range(i + 1, len(y_true)):
            total += 1
            dt = y_true[i] - y_true[j]
            dp = y_pred[i] - y_pred[j]
            if dt == 0 and dp == 0:
                agree += 1
            elif dt * dp > 0:
                agree += 1
    return agree / total if total else None


def load_fitted_params() -> EnergyParams | None:
    p = energy_results_dir() / "fitted_params.json"
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    return EnergyParams(
        alpha_kwh_per_km=float(data["alpha_kwh_per_km"]),
        p_aux_kw=float(data["p_aux_kw"]),
    )


def validate_surrogate(force: bool = False) -> dict[str, Any]:
    out = energy_results_dir() / "validation.json"
    if out.is_file() and not force:
        return json.loads(out.read_text(encoding="utf-8"))

    results_csv = energy_results_dir() / "probe_results.csv"
    if not results_csv.is_file():
        return {"status": "blocked", "reason": "probe_results.csv missing; run energy probe"}

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    holdout_frac = float(cfg.get("energy", {}).get("validation_holdout_fraction", 0.25))
    seed = int(cfg.get("seed", 20261125))

    df = pd.read_csv(results_csv)
    df = df[df["probe_energy_kwh"].notna()]
    df = df[(df["distance_km"] > 0) & (df["duration_hours"] > 0)]
    if df.empty:
        return {"status": "blocked", "reason": "no probes with measured energy"}

    rng = np.random.default_rng(seed)
    ids = df["probe_id"].astype(str).tolist()
    holdout_mask = np.array(
        [
            (int(stable_json_hash(i)[:8], 16) % 10_000) < int(holdout_frac * 10_000)
            for i in ids
        ]
    )
    if holdout_mask.sum() == 0 and len(df) > 1:
        holdout_mask[-1] = True
    if holdout_mask.sum() == len(df):
        holdout_mask[0] = False

    train = df.loc[~holdout_mask]
    test = df.loc[holdout_mask]

    # Fit E = alpha * km + p_aux * hours
    X_train = np.column_stack([train["distance_km"].values, train["duration_hours"].values])
    y_train = train["probe_energy_kwh"].values
    coef, *_ = np.linalg.lstsq(X_train, y_train, rcond=None)
    alpha, p_aux = float(coef[0]), float(coef[1])
    fit_note = "unconstrained"
    if p_aux < 0 or alpha < 0:
        # Regen-dominated or degenerate fit: enforce nonnegative surrogate coefficients.
        alpha = float(
            np.linalg.lstsq(
                train["distance_km"].values.reshape(-1, 1),
                y_train,
                rcond=None,
            )[0][0]
        )
        alpha = max(alpha, 0.0)
        p_aux = 0.0
        fit_note = "p_aux_clipped_nonnegative_regen_dominated"

    fitted = {
        "alpha_kwh_per_km": alpha,
        "p_aux_kw": p_aux,
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "seed": seed,
        "note": fit_note,
    }
    atomic_write_json(energy_results_dir() / "fitted_params.json", fitted)

    params = EnergyParams(alpha, p_aux)

    def _metrics(part: pd.DataFrame) -> dict[str, Any]:
        if part.empty:
            return {"n": 0}
        pred = (
            params.alpha_kwh_per_km * part["distance_km"].values
            + params.p_aux_kw * part["duration_hours"].values
        )
        y = part["probe_energy_kwh"].values
        err = pred - y
        usable = float(cfg.get("energy", {}).get("usable_capacity_kwh") or 26.8)
        return {
            "n": int(len(part)),
            "bias_kwh_mean": float(np.mean(err)),
            "mae_kwh": float(np.mean(np.abs(err))),
            "median_abs_error_kwh": float(np.median(np.abs(err))),
            "p90_abs_error_kwh": float(np.quantile(np.abs(err), 0.9)),
            "mape_capacity_pct": float(np.mean(np.abs(err)) / usable * 100),
            "ranking_concordance": _concordance(y, pred),
        }

    report: dict[str, Any] = {
        "status": "ok",
        "params": fitted,
        "train_metrics": _metrics(train),
        "holdout_metrics": _metrics(test),
        "probe_results_csv": str(results_csv),
        "units": {"energy": "kWh", "alpha": "kWh/km", "p_aux": "kW", "probe_battery": "Wh->kWh"},
        "limitations": [
            "Positive surrogate; signed regeneration from SUMO not fully captured.",
            "Training split frozen by probe_id hash.",
        ],
    }
    atomic_write_json(out, report)
    atomic_write_json(results_dir() / "energy_validation.json", report)

    # Update profiles defaults for downstream pilot if missing explicit cfg
    profiles_path = results_dir() / "energy" / "pilot_energy_params.json"
    atomic_write_json(profiles_path, {"primary_surrogate": fitted})
    return report