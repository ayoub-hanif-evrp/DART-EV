"""Stage 5 analysis: estimator validation, policy contrasts, censoring (Prompt 05)."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
import yaml

from dart_ev.paths import project_root
from dart_ev.stage5.assignment_map import audit_cardinality

def load_stage5_config() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage5.yaml").read_text(encoding="utf-8"))
from dart_ev.util.atomic_io import atomic_write_json

CAUSAL_ESTIMATORS = ("F0", "F1", "F4", "F5", "F6")
RETRO_ESTIMATORS = ("F2", "F3")
ALL_ESTIMATORS = CAUSAL_ESTIMATORS + RETRO_ESTIMATORS


def phase_dir(phase: str) -> Path:
    return project_root() / "results" / "stage5" / phase


def primary_outcomes_ready() -> bool:
    d = phase_dir("primary_test")
    return (d / "probe_summary.json").is_file() or (d / "probe_results.csv").is_file()


def _read_csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.is_file() else None


def destination_balanced_mae(errors: pd.DataFrame, *, dest_col: str = "dest_edge", err_col: str = "abs_error_s") -> float:
    if errors.empty:
        return float("nan")
    by_dest = errors.groupby(dest_col)[err_col].mean()
    return float(by_dest.mean())


def destination_cluster_bootstrap(
    errors: pd.DataFrame,
    stat: Callable[[pd.DataFrame], float],
    *,
    dest_col: str = "dest_edge",
    seed: int,
    n_resamples: int = 2000,
) -> dict[str, float]:
    """Include every cluster draw, with a distinct group label for repeated destinations."""
    if errors.empty or dest_col not in errors.columns:
        return {"point": float("nan"), "p2_5": float("nan"), "p97_5": float("nan"), "n_destinations": 0}
    dests = errors[dest_col].astype(str).unique()
    if len(dests) == 0:
        return {"point": float("nan"), "p2_5": float("nan"), "p97_5": float("nan"), "n_destinations": 0}
    grouped = {d: errors[errors[dest_col].astype(str) == d] for d in dests}
    point = float(stat(errors))
    rng = np.random.default_rng(seed)
    boots: list[float] = []
    for _ in range(n_resamples):
        sample_dests = rng.choice(dests, size=len(dests), replace=True)
        parts = [grouped[str(d)].assign(**{dest_col: draw}) for draw, d in enumerate(sample_dests)]
        sample_df = pd.concat(parts, ignore_index=True) if parts else errors.iloc[0:0]
        boots.append(float(stat(sample_df)))
    return {
        "point": point,
        "p2_5": float(np.percentile(boots, 2.5)),
        "p97_5": float(np.percentile(boots, 97.5)),
        "n_destinations": int(len(dests)),
        "n_resamples": n_resamples,
        "seed": seed,
    }


def build_route_error_table(
    phase: str,
    *,
    predictions: pd.DataFrame,
    outcomes: pd.DataFrame,
) -> pd.DataFrame:
    """One row per (execution_key, estimator) with signed/abs error on in-motion duration."""
    if predictions.empty or outcomes.empty:
        return pd.DataFrame()
    if "probe_id" in outcomes.columns and outcomes["probe_id"].notna().any():
        actual = outcomes.copy()
    else:
        actual = outcomes.copy()
    if "execution_key" in actual.columns:
        actual = actual.drop_duplicates(subset=["execution_key"])
    elif "path_hash" in actual.columns:
        dedupe_keys = [c for c in ("seed", "scenario", "requested_dep_s", "departure_s", "path_hash") if c in actual.columns]
        actual = actual.drop_duplicates(subset=dedupe_keys)
    if "requested_dep_s" not in actual.columns and "departure_s" in actual.columns:
        actual["requested_dep_s"] = actual["departure_s"]
    if "dest_edge" not in actual.columns and "case_id" in actual.columns:
        actual["dest_edge"] = actual["case_id"].astype(str).str.split("|").str[-1]
    key_cols = ["seed", "scenario", "path_hash", "policy", "role"]
    join_on_pred = ["seed", "scenario", "path_hash", "policy", "role"]
    if "execution_key" in actual.columns:
        exec_map = actual.drop_duplicates(subset=["execution_key"])
    else:
        exec_map = actual.drop_duplicates(subset=[c for c in key_cols if c in actual.columns])
    keep = [
        c
        for c in [
            "execution_key",
            "dest_edge",
            "seed",
            "scenario",
            "requested_dep_s",
            "path_hash",
            "duration_s",
            "completed",
        ]
        if c in exec_map.columns
    ]
    exec_map = exec_map[keep].copy()
    exec_map = exec_map[exec_map.get("completed", True) == True]  # noqa: E712
    exec_map["duration_s"] = pd.to_numeric(exec_map["duration_s"], errors="coerce")
    exec_map = exec_map[exec_map["duration_s"].map(math.isfinite)]

    pred = predictions.copy()
    if "requested_dep_s" not in pred.columns and "departure_s" in pred.columns:
        pred["requested_dep_s"] = pred["departure_s"]
    pred["pred_time_s"] = pd.to_numeric(pred["pred_time_s"], errors="coerce")
    pred = pred[pred["estimator"].isin(ALL_ESTIMATORS)]
    route_keys = [c for c in ("seed", "scenario", "requested_dep_s", "path_hash", "estimator") if c in pred.columns]
    if route_keys:
        pred = pred.sort_values(route_keys).drop_duplicates(subset=route_keys, keep="first")
    if "execution_key" in pred.columns:
        merged = pred.merge(exec_map, on="execution_key", how="inner", suffixes=("", "_act"))
    else:
        merge_keys = [c for c in join_on_pred + ["requested_dep_s"] if c in pred.columns and c in exec_map.columns]
        if "requested_dep_s" not in merge_keys and "departure_s" in pred.columns:
            pred["departure_s"] = pred["departure_s"]
            exec_map["departure_s"] = exec_map["requested_dep_s"]
            merge_keys = [c for c in join_on_pred + ["departure_s"] if c in pred.columns and c in exec_map.columns]
        merged = pred.merge(exec_map, on=merge_keys, how="inner", suffixes=("", "_act"))
    if merged.empty and "execution_key" in exec_map.columns:
        # fall back: unique route = path_hash within seed/scenario/departure
        route_actual = exec_map.drop_duplicates(subset=["execution_key"])
        route_pred = pred.drop_duplicates(subset=["path_hash", "estimator", "seed", "scenario", "requested_dep_s"])
        merged = route_pred.merge(
            route_actual.drop(columns=[c for c in ("policy", "role") if c in route_actual.columns]),
            on=[c for c in ("seed", "scenario", "requested_dep_s", "path_hash") if c in route_pred.columns],
            how="inner",
        )
    merged["signed_error_s"] = merged["pred_time_s"] - merged["duration_s"]
    merged["abs_error_s"] = merged["signed_error_s"].abs()
    merged["phase"] = phase
    if "execution_key" not in merged.columns and "path_hash" in merged.columns:
        merged["execution_key"] = (
            merged["seed"].astype(str)
            + "|"
            + merged["scenario"].astype(str)
            + "|"
            + merged["requested_dep_s"].astype(str)
            + "|"
            + merged["path_hash"].astype(str)
        )
    return merged


def estimator_summary_table(err: pd.DataFrame) -> pd.DataFrame:
    if err.empty:
        return pd.DataFrame()
    rows = []
    for est in ALL_ESTIMATORS:
        sub = err[err["estimator"] == est]
        if sub.empty:
            continue
        rows.append(
            {
                "estimator": est,
                "n_routes": int(sub["execution_key"].nunique()),
                "n_rows": int(len(sub)),
                "mae_s": float(sub["abs_error_s"].mean()),
                "median_ae_s": float(sub["abs_error_s"].median()),
                "rmse_s": float(np.sqrt((sub["signed_error_s"] ** 2).mean())),
                "median_bias_s": float(sub["signed_error_s"].median()),
                "mean_bias_s": float(sub["signed_error_s"].mean()),
                "p90_ae_s": float(sub["abs_error_s"].quantile(0.90)),
                "dest_balanced_mae_s": destination_balanced_mae(sub),
            }
        )
    return pd.DataFrame(rows)


def censoring_audit(phase: str, role_outcomes: pd.DataFrame, *, planned_path: Path | None = None) -> dict[str, Any]:
    assign_n = None
    if planned_path and planned_path.is_file():
        assign_n = len(pd.read_csv(planned_path))
    card = audit_cardinality(role_outcomes) if not role_outcomes.empty else {}
    n_roles = int(len(role_outcomes)) if not role_outcomes.empty else 0
    completed = int(role_outcomes["completed"].fillna(False).sum()) if "completed" in role_outcomes.columns else 0
    finite_dur = 0
    if "duration_s" in role_outcomes.columns:
        finite_dur = int(pd.to_numeric(role_outcomes["duration_s"], errors="coerce").map(math.isfinite).sum())
    k2 = role_outcomes[role_outcomes.get("k", 0) == 2] if not role_outcomes.empty and "k" in role_outcomes.columns else role_outcomes
    both_roles = 0
    paired_ok = 0
    if not k2.empty and "role" in k2.columns:
        for (_cid, _pol), g in k2.groupby(["case_id", "policy"]):
            roles = g[g["completed"] == True]  # noqa: E712
            if len(roles) < 2:
                continue
            both_roles += 1
            durs = pd.to_numeric(roles["duration_s"], errors="coerce")
            if durs.notna().sum() == 2 and durs.map(math.isfinite).all():
                paired_ok += 1
    return {
        "phase": phase,
        "n_planned_assignments": assign_n,
        "n_role_rows": n_roles,
        "n_completed": completed,
        "n_finite_duration": finite_dur,
        "completion_fraction": completed / n_roles if n_roles else float("nan"),
        "k2_policy_groups_with_two_completed_roles": both_roles,
        "k2_finite_paired_duration_groups": paired_ok,
        "paired_fraction_of_k2_groups": paired_ok / both_roles if both_roles else float("nan"),
        "cardinality_audit": card,
    }


def policy_contrast_summary(contrasts: pd.DataFrame) -> pd.DataFrame:
    """Signed deltas (baseline minus comparator) on common finite T2 request-to-arrival."""
    if contrasts.empty:
        return pd.DataFrame()
    pairs = [
        ("B3", "B1", "B1_T2_request_arrival_s", "B3_T2_request_arrival_s"),
        ("B3", "B2", "B2_T2_request_arrival_s", "B3_T2_request_arrival_s"),
        ("B3", "BH", "BH_T2_request_arrival_s", "B3_T2_request_arrival_s"),
        ("BR", "BH", "BH_T2_request_arrival_s", "BR_T2_request_arrival_s"),
        ("BR", "B3", "B3_T2_request_arrival_s", "BR_T2_request_arrival_s"),
    ]
    rows = []
    for base, comp, col_b, col_c in pairs:
        if col_b not in contrasts.columns or col_c not in contrasts.columns:
            continue
        sub = contrasts.copy()
        sub[col_b] = pd.to_numeric(sub[col_b], errors="coerce")
        sub[col_c] = pd.to_numeric(sub[col_c], errors="coerce")
        sub = sub[sub[col_b].map(math.isfinite) & sub[col_c].map(math.isfinite)]
        if sub.empty:
            continue
        delta = sub[col_b] - sub[col_c]
        wins = int((delta > 0).sum())
        ties = int((delta == 0).sum())
        losses = int((delta < 0).sum())
        rows.append(
            {
                "baseline": base,
                "comparator": comp,
                "metric": "T2_request_arrival_s",
                "n": int(len(sub)),
                "median_delta_s": float(delta.median()),
                "mean_delta_s": float(delta.mean()),
                "wins_ties_losses": [wins, ties, losses],
                "positive_fraction": float((delta > 0).mean()),
            }
        )
    return pd.DataFrame(rows)


def _md_table(df: pd.DataFrame, float_cols: int = 2) -> str:
    if df.empty:
        return "_No rows._\n"
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda x: f"{x:.{float_cols}f}" if math.isfinite(float(x)) else "")
    headers = "| " + " | ".join(str(c) for c in d.columns) + " |"
    sep = "| " + " | ".join("---" for _ in d.columns) + " |"
    body = "\n".join("| " + " | ".join(str(v) for v in row) + " |" for row in d.astype(str).values)
    return f"{headers}\n{sep}\n{body}\n"


def write_estimator_validation_md(
    path: Path,
    *,
    phase_summaries: list[dict[str, Any]],
    estimator_tables: dict[str, pd.DataFrame],
) -> None:
    lines = [
        "# Estimator validation (Stage 5)",
        "",
        f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
        "",
        "Primary endpoint for estimator screens: **in-motion route duration** on matched unique executions.",
        "Causal estimators F0/F1/F4/F5/F6 are reported separately from retrospective F2/F3.",
        "",
    ]
    for ps in phase_summaries:
        lines.append(f"## Phase: `{ps['phase']}` ({ps.get('status', 'unknown')})")
        lines.append("")
        if ps.get("note"):
            lines.append(ps["note"])
            lines.append("")
        est_df = estimator_tables.get(ps["phase"], pd.DataFrame())
        lines.append("### Summary by estimator (common matched routes)")
        lines.append("")
        lines.append(_md_table(est_df))
        lines.append("")
        if ps.get("bootstrap"):
            lines.append("### Destination-cluster bootstrap (dest-balanced MAE, F1)")
            lines.append("")
            lines.append("```json")
            lines.append(json.dumps(ps["bootstrap"], indent=2))
            lines.append("```")
            lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_historical_calibration_audit_md(path: Path, *, sections: list[str]) -> None:
    header = [
        "# Historical and calibration audit",
        "",
        f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
        "",
        "Retrospective Stage 4 microscopic audit is **separate** from the frozen Stage 5 test campaign.",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(header + sections), encoding="utf-8")


def analyze_phase(phase: str, cfg: dict[str, Any]) -> dict[str, Any]:
    out_dir = phase_dir(phase)
    pred = _read_csv(out_dir / "predictions" / "estimator_predictions.csv")
    probes = _read_csv(out_dir / "probe_results.csv")
    roles = _read_csv(out_dir / "role_outcomes.csv")
    contrasts = _read_csv(out_dir / "policy_contrasts.csv")
    planned = out_dir / "role_assignments_planned.csv"
    outcomes = probes if probes is not None else roles
    if roles is None and probes is not None:
        roles = probes
    if pred is None or outcomes is None:
        return {"phase": phase, "status": "missing_artifacts", "ready": False}

    err = build_route_error_table(phase, predictions=pred, outcomes=outcomes)
    est_tbl = estimator_summary_table(err)
    analysis_dir = project_root() / "results" / "stage5" / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    err.to_csv(analysis_dir / f"route_errors_{phase}.csv", index=False)
    est_tbl.to_csv(analysis_dir / f"estimator_summary_{phase}.csv", index=False)
    cens = censoring_audit(phase, roles, planned_path=planned)
    atomic_write_json(analysis_dir / f"censoring_audit_{phase}.json", cens)
    pol = policy_contrast_summary(contrasts) if contrasts is not None else pd.DataFrame()
    if not pol.empty:
        pol.to_csv(analysis_dir / f"policy_contrasts_summary_{phase}.csv", index=False)

    gates = cfg.get("gates_v5", {})
    seed = int(gates.get("bootstrap_seed", 20261201))
    n_boot = int(gates.get("bootstrap_resamples", 2000))
    f1 = err[err["estimator"] == "F1"]
    boot_f1 = destination_cluster_bootstrap(
        f1,
        lambda df: destination_balanced_mae(df),
        seed=seed,
        n_resamples=n_boot,
    )
    return {
        "phase": phase,
        "status": "ok",
        "ready": True,
        "n_route_error_rows": int(len(err)),
        "estimator_summary": est_tbl.to_dict(orient="records"),
        "censoring": cens,
        "policy_contrasts": pol.to_dict(orient="records"),
        "bootstrap_f1_dest_mae": boot_f1,
    }


def run_stage5_analysis(*, force: bool = False) -> dict[str, Any]:
    """Write analysis artifacts and markdown reports (calibration now; primary when present)."""
    root = project_root()
    cfg = load_stage5_config()
    rep_dir = root / "reports" / "stage5"
    rep_dir.mkdir(parents=True, exist_ok=True)

    phases: list[str] = ["calibration"]
    if primary_outcomes_ready():
        phases.append("primary_test")

    phase_results: list[dict[str, Any]] = []
    estimator_tables: dict[str, pd.DataFrame] = {}
    for ph in phases:
        pr = analyze_phase(ph, cfg)
        phase_results.append(pr)
        p = root / "results" / "stage5" / "analysis" / f"estimator_summary_{ph}.csv"
        estimator_tables[ph] = _read_csv(p) if p.is_file() else pd.DataFrame()

    # Historical audit pointer
    hist_path = root / "results" / "stage5" / "historical_audit" / "historical_audit_summary.json"
    hist = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.is_file() else {}
    f6_path = root / "results" / "stage5" / "calibration" / "f6_locked.json"
    f6 = json.loads(f6_path.read_text(encoding="utf-8")) if f6_path.is_file() else {}

    phase_summaries = []
    for pr in phase_results:
        note = None
        if pr["phase"] == "primary_test":
            note = "Frozen primary test outcomes."
        elif pr["phase"] == "calibration":
            note = "Calibration cohort only — not used for confirmatory measurement screens."
        phase_summaries.append(
            {
                "phase": pr["phase"],
                "status": pr.get("status"),
                "note": note,
                "bootstrap": pr.get("bootstrap_f1_dest_mae"),
            }
        )

    write_estimator_validation_md(
        rep_dir / "ESTIMATOR_VALIDATION.md",
        phase_summaries=phase_summaries,
        estimator_tables=estimator_tables,
    )

    cal_pr = next((x for x in phase_results if x["phase"] == "calibration"), {})
    hist_sections = [
        "## Stage 4 historical microscopic audit (reproduced)",
        "",
        f"Source: `results/stage5/historical_audit/historical_audit_summary.json`",
        "",
    ]
    if hist:
        panel = hist.get("probe_panel", {})
        hist_sections.append(
            f"- Corrected 36-case duration delta median: **{panel.get('corrected_duration_delta', {}).get('median', 'n/a')} s** "
            f"(wins/ties/losses {panel.get('corrected_duration_delta', {}).get('wins_ties_losses', 'n/a')})."
        )
        hist_sections.append(
            f"- Corrected request-to-arrival delta median: **{panel.get('corrected_arrival_requested_delta', {}).get('median', 'n/a')} s**."
        )
        hist_sections.append(f"- Legacy Gate C pair coverage: **{hist.get('gate_C', {}).get('pair_coverage_fraction', 'n/a')}** (unchanged FAIL).")
        hist_sections.append("")
    else:
        hist_sections.append("_Historical audit JSON not found — run `dart-ev stage5 historical-audit`._\n")

    hist_sections.extend(
        [
            "## F6 calibration (pre-test freeze)",
            "",
            f"- Locked parameters: `results/stage5/calibration/f6_locked.json`",
            "",
        ]
    )
    if f6:
        hist_sections.append(
            f"- Status: **{f6.get('status')}**, calibrated={f6.get('calibrated')}, "
            f"λ={f6.get('lambda_veh_s')}, θ={f6.get('theta_s')} s, "
            f"complete fraction={f6.get('calibration_complete_fraction')}."
        )
        best = sorted(f6.get("grid_objectives", []), key=lambda g: g.get("dest_balanced_mae_s", 1e9))[:3]
        if best:
            hist_sections.append("- Lowest grid MAE (top 3):")
            for g in best:
                hist_sections.append(
                    f"  - λ={g['lambda_veh_s']}, θ={g['theta_s']}: dest-balanced MAE **{g['dest_balanced_mae_s']:.2f} s** (n={g['n_rows']})"
                )
        hist_sections.append("")
    if cal_pr.get("censoring"):
        c = cal_pr["censoring"]
        hist_sections.extend(
            [
                "## Calibration probe censoring",
                "",
                f"- Role completion fraction: **{c.get('completion_fraction')}** ({c.get('n_completed')}/{c.get('n_role_rows')}).",
                f"- k=2 finite paired duration groups: **{c.get('k2_finite_paired_duration_groups')}** / "
                f"{c.get('k2_policy_groups_with_two_completed_roles')}.",
                "",
            ]
        )
    if cal_pr.get("policy_contrasts"):
        hist_sections.append("## Calibration policy contrasts (descriptive)")
        hist_sections.append("")
        hist_sections.append(_md_table(pd.DataFrame(cal_pr["policy_contrasts"])))
        hist_sections.append("")

    primary_pending = "primary_test" not in phases
    if primary_pending:
        hist_sections.extend(
            [
                "## Primary test campaign",
                "",
                "**Pending** — `results/stage5/primary_test/probe_summary.json` not yet present. "
                "Background simulations under `results/stage5/simulations/primary_test/` may exist without microscopic outcomes.",
                "",
            ]
        )

    write_historical_calibration_audit_md(rep_dir / "HISTORICAL_AND_CALIBRATION_AUDIT.md", sections=hist_sections)

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "phases_analyzed": phases,
        "primary_outcomes_present": not primary_pending,
        "phase_results": phase_results,
        "reports": {
            "estimator_validation": str(rep_dir / "ESTIMATOR_VALIDATION.md"),
            "historical_calibration_audit": str(rep_dir / "HISTORICAL_AND_CALIBRATION_AUDIT.md"),
        },
    }
    atomic_write_json(root / "results" / "stage5" / "analysis" / "analysis_summary.json", summary)
    return summary


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    print(json.dumps(run_stage5_analysis(force=args.force), indent=2))
