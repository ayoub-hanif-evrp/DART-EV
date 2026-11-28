"""Stage 5 measurement validation gates (frozen config; primary test when available)."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.paths import project_root
from dart_ev.stage5.analyze import (
    build_route_error_table,
    destination_balanced_mae,
    destination_cluster_bootstrap,
    primary_outcomes_ready,
)
from dart_ev.stage5.assignment_map import audit_cardinality
from dart_ev.util.atomic_io import atomic_write_json


def load_stage5_config() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage5.yaml").read_text(encoding="utf-8"))


def _phase_primary_dir() -> Path:
    return project_root() / "results" / "stage5" / "primary_test"


def _load_primary_tables() -> dict[str, pd.DataFrame | None]:
    d = _phase_primary_dir()
    out: dict[str, pd.DataFrame | None] = {}
    for name in (
        "role_outcomes",
        "probe_results",
        "policy_contrasts",
        "role_assignments_planned",
    ):
        p = d / f"{name}.csv"
        out[name] = pd.read_csv(p) if p.is_file() else None
    pred = d / "predictions" / "estimator_predictions.csv"
    out["predictions"] = pd.read_csv(pred) if pred.is_file() else None
    return out


def _pair_max_predicted(g: pd.DataFrame, estimator: str) -> float:
    vals = []
    for role in ("primary", "secondary"):
        row = g[(g["role"] == role) & (g["estimator"] == estimator)]
        if row.empty:
            continue
        v = float(row.iloc[0]["pred_time_s"])
        if math.isfinite(v):
            vals.append(v)
    return float(max(vals)) if len(vals) == 2 else float("nan")


def _pair_max_actual(g: pd.DataFrame, col: str) -> float:
    vals = []
    for role in ("primary", "secondary"):
        row = g[(g["role"] == role) & (g.get("completed", False) == True)]  # noqa: E712
        if row.empty:
            continue
        v = pd.to_numeric(row.iloc[0].get(col), errors="coerce")
        if v is not None and math.isfinite(float(v)):
            vals.append(float(v))
    return float(max(vals)) if len(vals) == 2 else float("nan")


def _integrity_gate(roles: pd.DataFrame, planned: pd.DataFrame | None, gates: dict[str, Any]) -> dict[str, Any]:
    min_frac = float(gates.get("integrity_min_valid_paired_fraction", 0.90))
    card = audit_cardinality(roles, joined=roles) if not roles.empty else {}
    k2 = roles[roles.get("k", 0) == 2] if not roles.empty and "k" in roles.columns else pd.DataFrame()
    groups = 0
    paired_finite = 0
    for (_cid, _pol), g in k2.groupby(["case_id", "policy"]) if not k2.empty and "policy" in k2.columns else []:
        groups += 1
        act = _pair_max_actual(g, "duration_s")
        if math.isfinite(act):
            paired_finite += 1
    frac = paired_finite / groups if groups else 0.0
    by_seed: dict[str, Any] = {}
    if "seed" in k2.columns:
        for seed, gs in k2.groupby("seed"):
            gn = gf = 0
            for (_cid, _pol), g in gs.groupby(["case_id", "policy"]):
                gn += 1
                if math.isfinite(_pair_max_actual(g, "duration_s")):
                    gf += 1
            by_seed[str(seed)] = {"paired_finite_fraction": gf / gn if gn else 0.0, "n_groups": gn}
    passed = frac >= min_frac and all(
        v.get("paired_finite_fraction", 0) >= min_frac for v in by_seed.values()
    ) if by_seed else frac >= min_frac
    return {
        "passed": passed if groups > 0 else None,
        "paired_finite_fraction": frac,
        "n_k2_policy_groups": groups,
        "n_finite_paired": paired_finite,
        "min_required_fraction": min_frac,
        "per_seed": by_seed,
        "cardinality": card,
        "n_planned_assignments": int(len(planned)) if planned is not None else None,
    }


def _diagnosis_screen(
    roles: pd.DataFrame,
    predictions: pd.DataFrame,
    err: pd.DataFrame,
    gates: dict[str, Any],
    *,
    seed_boot: int,
    n_boot: int,
) -> dict[str, Any]:
    mae_min = float(gates.get("diagnosis_f1_mae_min_s", 60))
    disagree_min = float(gates.get("diagnosis_deadline_disagree_min_frac", 0.10))
    deadline_s = 15.0 * 60.0
    f1_err = err[err["estimator"] == "F1"]
    per_seed_mae: dict[str, float] = {}
    if "seed" in f1_err.columns:
        for seed, g in f1_err.groupby("seed"):
            per_seed_mae[str(seed)] = destination_balanced_mae(g)
    mae_ok = bool(per_seed_mae) and all(v >= mae_min for v in per_seed_mae.values())
    overall_mae = destination_balanced_mae(f1_err) if not f1_err.empty else float("nan")

    disagree_n = 0
    valid_pairs = 0
    b3_roles = roles[(roles["policy"] == "B3") & (roles["k"] == 2)] if not roles.empty else pd.DataFrame()
    if not b3_roles.empty and not predictions.empty:
        f1p = predictions[predictions["estimator"] == "F1"].copy()
        join_cols = [c for c in ("seed", "scenario", "departure_s", "path_hash", "policy", "role") if c in f1p.columns and c in b3_roles.columns]
        for _cid, g in b3_roles.groupby("case_id"):
            pred_vals: list[float] = []
            act_vals: list[float] = []
            for _, row in g.iterrows():
                pr = f1p
                for c in join_cols:
                    pr = pr[pr[c] == row[c]]
                if pr.empty and "path_hash" in f1p.columns:
                    pr = f1p[
                        (f1p["path_hash"] == row.get("path_hash"))
                        & (f1p["seed"] == row.get("seed"))
                        & (f1p["scenario"] == row.get("scenario"))
                    ]
                if pr.empty:
                    continue
                pv = float(pr.iloc[0]["pred_time_s"])
                if math.isfinite(pv):
                    pred_vals.append(pv)
                if row.get("completed") == True:  # noqa: E712
                    dv = pd.to_numeric(row.get("duration_s"), errors="coerce")
                    if math.isfinite(float(dv)):
                        act_vals.append(float(dv))
            if len(pred_vals) == 2 and len(act_vals) == 2:
                valid_pairs += 1
                pred_t2 = max(pred_vals)
                act_t2 = max(act_vals)
                if (pred_t2 <= deadline_s) != (act_t2 <= deadline_s):
                    disagree_n += 1
    disagree_frac = disagree_n / valid_pairs if valid_pairs else float("nan")
    diag_pass = mae_ok and math.isfinite(disagree_frac) and disagree_frac >= disagree_min
    return {
        "passed": diag_pass if not f1_err.empty else None,
        "f1_dest_balanced_mae_s": overall_mae,
        "f1_dest_balanced_mae_per_seed": per_seed_mae,
        "mae_threshold_s": mae_min,
        "mae_screen_ok_both_seeds": mae_ok,
        "b3_f1_deadline_disagreement_fraction": disagree_frac,
        "disagreement_threshold": disagree_min,
        "n_valid_b3_pairs_deadline_check": int(valid_pairs),
        "n_b3_deadline_disagreements": int(disagree_n),
        "bootstrap_f1_dest_mae": destination_cluster_bootstrap(
            f1_err, lambda df: destination_balanced_mae(df), seed=seed_boot, n_resamples=n_boot
        )
        if not f1_err.empty
        else {},
    }


def _mitigation_estimator_pass(
    err: pd.DataFrame,
    mit_id: str,
    *,
    gates: dict[str, Any],
    seed_boot: int,
    n_boot: int,
) -> dict[str, Any]:
    abs_red = float(gates.get("mitigation_mae_reduce_abs_s", 30))
    rel_red = float(gates.get("mitigation_mae_reduce_rel", 0.10))
    sub_m = err[err["estimator"] == mit_id]
    sub_f1 = err[err["estimator"] == "F1"]
    sub_f5 = err[err["estimator"] == "F5"]
    if sub_m.empty or sub_f1.empty or sub_f5.empty:
        return {"estimator": mit_id, "passed": None, "reason": "missing_estimator_rows"}

    keys = ["execution_key"]
    common = sub_m.merge(sub_f1[keys + ["abs_error_s"]], on=keys, suffixes=("", "_f1"))
    common = common.merge(sub_f5[keys + ["abs_error_s"]], on=keys, suffixes=("", "_f5"))
    common["reduction_vs_f1"] = common["abs_error_s_f1"] - common["abs_error_s"]
    common["reduction_vs_f5"] = common["abs_error_s_f5"] - common["abs_error_s"]

    def _per_seed_reduce(df: pd.DataFrame, col: str) -> dict[str, float]:
        out: dict[str, float] = {}
        if "seed" not in df.columns:
            return out
        for seed, g in df.groupby("seed"):
            m_mae = destination_balanced_mae(g.rename(columns={col: "abs_error_s"}))
            out[str(seed)] = m_mae
        return out

    mae_m = destination_balanced_mae(sub_m)
    mae_f1 = destination_balanced_mae(sub_f1)
    mae_f5 = destination_balanced_mae(sub_f5)
    red_f1 = mae_f1 - mae_m
    red_f5 = mae_f5 - mae_m

    per_seed_m = {}
    per_seed_f1 = {}
    per_seed_f5 = {}
    if "seed" in common.columns:
        for seed, g in common.groupby("seed"):
            per_seed_m[str(seed)] = destination_balanced_mae(sub_m[sub_m["seed"] == seed])
            per_seed_f1[str(seed)] = destination_balanced_mae(sub_f1[sub_f1["seed"] == seed])
            per_seed_f5[str(seed)] = destination_balanced_mae(sub_f5[sub_f5["seed"] == seed])

    def _seed_ok(per_m: dict[str, float], per_b: dict[str, float]) -> bool:
        if not per_m or not per_b:
            return False
        for s in per_m:
            if s not in per_b:
                return False
            if per_b[s] - per_m[s] < abs_red and (per_b[s] - per_m[s]) / per_b[s] < rel_red:
                return False
        return True

    # destination-balanced mean reduction
    def _dest_mean_reduction(df: pd.DataFrame, col: str) -> float:
        by_dest = df.groupby("dest_edge")[col].mean()
        return float(by_dest.mean())

    boot_red_f1 = destination_cluster_bootstrap(
        common,
        lambda df: _dest_mean_reduction(df, "reduction_vs_f1"),
        dest_col="dest_edge",
        seed=seed_boot,
        n_resamples=n_boot,
    )
    boot_red_f5 = destination_cluster_bootstrap(
        common,
        lambda df: _dest_mean_reduction(df, "reduction_vs_f5"),
        dest_col="dest_edge",
        seed=seed_boot + 7,
        n_resamples=n_boot,
    )
    ci_f1_above_zero = boot_red_f1["p2_5"] > 0
    ci_f5_above_zero = boot_red_f5["p2_5"] > 0
    threshold_f1 = red_f1 >= abs_red and (red_f1 / mae_f1 if mae_f1 else 0) >= rel_red
    threshold_f5 = red_f5 >= abs_red and (red_f5 / mae_f5 if mae_f5 else 0) >= rel_red
    both_seeds = _seed_ok(per_seed_m, per_seed_f1) and _seed_ok(per_seed_m, per_seed_f5)
    passed = threshold_f1 and threshold_f5 and both_seeds and ci_f1_above_zero and ci_f5_above_zero
    return {
        "estimator": mit_id,
        "passed": passed,
        "dest_balanced_mae_s": mae_m,
        "f1_mae_s": mae_f1,
        "f5_mae_s": mae_f5,
        "reduction_vs_f1_s": red_f1,
        "reduction_vs_f5_s": red_f5,
        "per_seed_mae": per_seed_m,
        "bootstrap_reduction_vs_f1": boot_red_f1,
        "bootstrap_reduction_vs_f5": boot_red_f5,
        "ci_lower_above_zero_vs_f1": ci_f1_above_zero,
        "ci_lower_above_zero_vs_f5": ci_f5_above_zero,
    }


def _mitigation_screen(err: pd.DataFrame, gates: dict[str, Any], seed_boot: int, n_boot: int) -> dict[str, Any]:
    f4 = _mitigation_estimator_pass(err, "F4", gates=gates, seed_boot=seed_boot, n_boot=n_boot)
    f6 = _mitigation_estimator_pass(err, "F6", gates=gates, seed_boot=seed_boot + 3, n_boot=n_boot)
    passed = bool(f4.get("passed")) or bool(f6.get("passed"))
    return {"passed": passed, "F4": f4, "F6": f6}


def _operational_screen(contrasts: pd.DataFrame, gates: dict[str, Any], seed_boot: int, n_boot: int) -> dict[str, Any]:
    med_min = float(gates.get("operational_median_benefit_s", 60))
    success_drop_max = float(gates.get("operational_success_drop_max_pp", 5.0)) / 100.0
    min_pair = float(gates.get("integrity_min_valid_paired_fraction", 0.90))
    comparisons = [
        ("B3", "BH", "BH_T2_request_arrival_s", "B3_T2_request_arrival_s"),
        ("BR", "BH", "BH_T2_request_arrival_s", "BR_T2_request_arrival_s"),
    ]
    screens: dict[str, Any] = {}
    any_pass = False
    for name, (comp, base, col_b, col_c) in zip(("B3_vs_BH", "BR_vs_BH"), comparisons):
        if contrasts is None or col_b not in contrasts.columns or col_c not in contrasts.columns:
            screens[name] = {"passed": None, "reason": "missing_columns"}
            continue
        sub = contrasts.copy()
        sub[col_b] = pd.to_numeric(sub[col_b], errors="coerce")
        sub[col_c] = pd.to_numeric(sub[col_c], errors="coerce")
        sub = sub[sub[col_b].map(math.isfinite) & sub[col_c].map(math.isfinite)]
        if sub.empty:
            screens[name] = {"passed": None, "n": 0}
            continue
        delta = sub[col_b] - sub[col_c]  # positive => comp faster
        per_seed_med: dict[str, float] = {}
        if "seed" in sub.columns:
            for seed, g in sub.groupby("seed"):
                per_seed_med[str(seed)] = float(g[col_b].sub(g[col_c]).median())
        med = float(delta.median())
        boot_df = sub.copy()
        boot_df["delta_s"] = delta
        boot = destination_cluster_bootstrap(
            boot_df.rename(columns={"dest_edge": "dest_edge"}),
            lambda df: float(df["delta_s"].median()),
            dest_col="dest_edge",
            seed=seed_boot + (11 if "BR" in name else 5),
            n_resamples=n_boot,
        )
        seeds_positive = bool(per_seed_med) and all(v > 0 for v in per_seed_med.values())
        ok = med >= med_min and seeds_positive and boot["p2_5"] > 0
        common_frac = len(sub) / len(contrasts) if len(contrasts) else 0
        ok = ok and common_frac >= min_pair
        screens[name] = {
            "passed": ok,
            "n_common": int(len(sub)),
            "median_benefit_s": med,
            "per_seed_median_s": per_seed_med,
            "bootstrap_median": boot,
            "median_threshold_s": med_min,
        }
        any_pass = any_pass or ok
    return {"passed": any_pass, "screens": screens}


def _measurement_verdict(
    integrity: dict[str, Any],
    diagnosis: dict[str, Any],
    mitigation: dict[str, Any],
    *,
    outcomes_present: bool,
) -> str:
    if not outcomes_present:
        return "PENDING-PRIMARY-OUTCOMES"
    if integrity.get("passed") is not True:
        return "BLOCKED-INTEGRITY"
    diag = diagnosis.get("passed") is True
    mit = mitigation.get("passed") is True
    if diag or mit:
        if diag and not mit:
            return "VALIDATED-MEASUREMENT-DIAGNOSIS"
        if mit:
            return "VALIDATED-MEASUREMENT-CONTRIBUTION"
    return "DESCRIPTIVE-ONLY"


def _pending_payload(cfg: dict[str, Any], gates: dict[str, Any]) -> dict[str, Any]:
    root = project_root()
    cal_summary = root / "results" / "stage5" / "calibration" / "probe_summary.json"
    hist = root / "results" / "stage5" / "historical_audit" / "historical_audit_summary.json"
    cal = json.loads(cal_summary.read_text(encoding="utf-8")) if cal_summary.is_file() else {}
    ha = json.loads(hist.read_text(encoding="utf-8")) if hist.is_file() else {}
    return {
        "status": "pending_primary_outcomes",
        "primary_outcomes_present": False,
        "measurement_verdict": "PENDING-PRIMARY-OUTCOMES",
        "note": "Integrity/diagnosis/mitigation/operational screens require primary_test probe outcomes.",
        "gates_config": gates,
        "calibration_evidence": {
            "probe_summary": cal,
            "f6_locked": (root / "results" / "stage5" / "calibration" / "f6_locked.json").is_file(),
        },
        "historical_audit_summary": {
            "gate_C_pair_coverage": ha.get("gate_C", {}).get("pair_coverage_fraction"),
            "probe_panel_median_duration_delta_s": ha.get("probe_panel", {})
            .get("corrected_duration_delta", {})
            .get("median"),
        },
        "integrity_gate": {"passed": None},
        "diagnosis_screen": {"passed": None},
        "mitigation_screen": {"passed": None},
        "operational_screen": {"passed": None},
        "title": cfg.get("title"),
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }


def compute_gates_v5(*, force: bool = False) -> dict[str, Any]:
    root = project_root()
    out_gates = root / "results" / "stage5" / "gates_v5.json"
    out_legacy = root / "results" / "stage5" / "gates_v5_summary.json"
    if out_gates.is_file() and not force and not primary_outcomes_ready():
        return json.loads(out_gates.read_text(encoding="utf-8"))

    cfg = load_stage5_config()
    gates = dict(cfg.get("gates_v5", {}))
    seed_boot = int(gates.get("bootstrap_seed", 20261201))
    n_boot = int(gates.get("bootstrap_resamples", 2000))

    if not primary_outcomes_ready():
        summary = _pending_payload(cfg, gates)
        for path in (out_gates, out_legacy):
            atomic_write_json(path, summary)
        atomic_write_json(root / "reports" / "stage5" / "FINAL_DECISION.json", summary)
        return summary

    tables = _load_primary_tables()
    roles = tables.get("role_outcomes")
    if roles is None and tables.get("probe_results") is not None:
        roles = tables["probe_results"]
    predictions = tables.get("predictions")
    contrasts = tables.get("policy_contrasts")
    planned = tables.get("role_assignments_planned")
    if roles is None or predictions is None:
        summary = _pending_payload(cfg, gates)
        summary["note"] = "probe_summary present but role_outcomes or predictions missing"
        atomic_write_json(out_gates, summary)
        atomic_write_json(root / "reports" / "stage5" / "FINAL_DECISION.json", summary)
        return summary

    err = build_route_error_table("primary_test", predictions=predictions, outcomes=roles)
    integrity = _integrity_gate(roles, planned, gates)
    diagnosis = _diagnosis_screen(roles, predictions, err, gates, seed_boot=seed_boot, n_boot=n_boot)
    mitigation = _mitigation_screen(err, gates, seed_boot, n_boot)
    operational = _operational_screen(contrasts if contrasts is not None else pd.DataFrame(), gates, seed_boot, n_boot)
    verdict = _measurement_verdict(integrity, diagnosis, mitigation, outcomes_present=True)

    summary: dict[str, Any] = {
        "status": "computed",
        "primary_outcomes_present": True,
        "measurement_verdict": verdict,
        "gates_config": gates,
        "integrity_gate": integrity,
        "diagnosis_screen": diagnosis,
        "mitigation_screen": mitigation,
        "operational_screen": operational,
        "n_route_error_rows": int(len(err)),
        "title": cfg.get("title"),
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "legacy_stage4_note": "Stage 4 routing Gate C/M/H outcomes remain locked; these are new measurement screens only.",
    }
    for path in (out_gates, out_legacy):
        atomic_write_json(path, summary)
    atomic_write_json(root / "reports" / "stage5" / "FINAL_DECISION.json", summary)
    return summary