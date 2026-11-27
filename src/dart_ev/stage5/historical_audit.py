"""Independently reproduce Stage 04 researcher historical audit from frozen artifacts."""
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
from dart_ev.stage4.drainage import load_stage4_cost_bins
from dart_ev.stage4.gates import _paired_deltas
from dart_ev.util.atomic_io import atomic_write_json


def _join_key(row: pd.Series | dict) -> tuple:
    dest = str(row["case_dest"] if "case_dest" in row else row.get("dest_edge"))
    return (
        dest,
        str(row["scenario"]),
        int(row["departure_s"]),
        str(row["site_id"]),
        str(row["path_hash"]),
    )


def _wtl(deltas: np.ndarray) -> list[int]:
    return [int((deltas > 0).sum()), int((deltas == 0).sum()), int((deltas < 0).sum())]


def _stats(deltas: np.ndarray) -> dict[str, float | int]:
    if len(deltas) == 0:
        return {"n": 0, "median": float("nan"), "mean": float("nan"), "wins_ties_losses": [0, 0, 0]}
    return {
        "n": int(len(deltas)),
        "median": float(np.median(deltas)),
        "mean": float(np.mean(deltas)),
        "wins_ties_losses": _wtl(deltas),
    }


def _both_roles_present(g: pd.DataFrame, metric: str = "duration_s") -> bool:
    roles_ok = []
    for role in ("primary", "secondary"):
        rr = g[g["role"] == role]
        if rr.empty:
            return False
        v = rr.iloc[0][metric]
        roles_ok.append(v is not None and math.isfinite(float(v)))
    return all(roles_ok)


def _worst_pair(g: pd.DataFrame, metric: str) -> float:
    vals = []
    for role in ("primary", "secondary"):
        rr = g[g["role"] == role]
        if rr.empty:
            return float("nan")
        v = float(rr.iloc[0][metric])
        if not math.isfinite(v):
            return float("nan")
        vals.append(v)
    if len(vals) != 2:
        return float("nan")
    return float(max(vals))


def _count_policy_groups_both_roles(df: pd.DataFrame, metric: str = "duration_s") -> int:
    n = 0
    for (_d, _s, _p), g in df.groupby(["case_dest", "scenario", "policy"]):
        if _both_roles_present(g, metric):
            n += 1
    return n


def _count_cases_both_policies_both_roles(df: pd.DataFrame, metric: str = "duration_s") -> int:
    """(case_dest, scenario) with B1 and B3 each having primary+secondary."""
    n = 0
    for (_d, _s), _ in df.groupby(["case_dest", "scenario"]):
        g = df[(df["case_dest"] == _d) & (df["scenario"] == _s)]
        ok = True
        for pol in ("B1", "B3"):
            if not _both_roles_present(g[g["policy"] == pol], metric):
                ok = False
                break
        if ok:
            n += 1
    return n


def _horizon_end_from_bins(bins: dict[int, dict]) -> tuple[float, float, int]:
    if not bins:
        return 0.0, float("nan"), 0
    bin_starts = sorted(int(b) for b in bins.keys())
    last_begin = float(bin_starts[-1])
    edges = bins[bin_starts[-1]]
    ends: list[float] = []
    for rec in edges.values():
        if hasattr(rec, "end"):
            ends.append(float(rec.end))
        elif isinstance(rec, dict):
            ends.append(float(rec.get("end", last_begin + 60)))
    hz_end = float(max(ends)) if ends else last_begin + 60.0
    return hz_end, last_begin, len(bin_starts)


def _horizon_audit() -> dict[str, Any]:
    cfg = yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))
    configured = float(cfg["simulation"]["total_horizon_s"])
    out: dict[str, Any] = {"configured_total_horizon_s": configured, "by_scenario": {}}
    cases = pd.read_csv(project_root() / "results" / "stage4" / "development_cases.csv")
    for scenario in cfg["cohort"]["scenarios_development"]:
        meta_path = project_root() / "results" / "stage4" / "simulations" / scenario / "edgedata_bins_60.meta.json"
        run_path = project_root() / "results" / "stage4" / "simulations" / scenario / "run_summary.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        run = json.loads(run_path.read_text(encoding="utf-8")) if run_path.is_file() else {}
        bins = load_stage4_cost_bins(scenario)
        hz_end, last_bin_begin, n_bins = _horizon_end_from_bins(bins)
        hz_cases = cases[cases["scenario"] == scenario]["horizon_s"].dropna().unique().tolist()
        out["by_scenario"][scenario] = {
            "run_summary_end_s": run.get("end_s"),
            "meta_n_bins": meta.get("n_bins"),
            "parsed_n_bins": n_bins,
            "last_bin_begin_s": last_bin_begin,
            "parsed_horizon_end_s": hz_end,
            "effective_horizon_min_configured_s": min(configured, hz_end or configured),
            "effective_horizon_used_in_cases_s": hz_cases[0] if len(hz_cases) == 1 else hz_cases,
            "note": "experiment uses min(7200, cost.horizon_end_s() or configured)",
        }
    return out


def run_historical_audit() -> dict[str, Any]:
    root = project_root()
    out_dir = root / "results" / "stage5" / "historical_audit"
    report_dir = root / "reports" / "stage5"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    cfg = yaml.safe_load((root / "configs" / "stage4.yaml").read_text(encoding="utf-8"))
    freeze = json.loads((root / "results" / "stage4" / "freeze.json").read_text(encoding="utf-8"))
    dep_probe = int(cfg["cohort"]["probe_departure_s"])
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    probe_dests = set(str(x) for x in freeze["probe_destinations_dev"])
    scenarios = list(cfg["cohort"]["scenarios_development"])

    cases = pd.read_csv(root / "results" / "stage4" / "development_cases.csv")
    n_dest = int(cases["dest_edge"].nunique())

    # --- Gate C and related paired metrics ---
    cdf = _paired_deltas(cases, "B1", "B3", "fixed_pair_worst_s")
    b3b2 = _paired_deltas(cases, "B2", "B3", "fixed_pair_worst_s")
    b2b1 = _paired_deltas(cases, "B1", "B2", "fixed_pair_worst_s")
    planned_pairs = n_dest * len(scenarios) * len(cfg["cohort"]["departures_seconds"])
    gate_c = {
        "n_finite_paired": int(len(cdf)),
        "planned_pairs": planned_pairs,
        "pair_coverage_fraction": float(len(cdf) / planned_pairs) if planned_pairs else 0.0,
        "median_B1_minus_B3_fixed_pair_s": float(cdf["delta"].median()) if not cdf.empty else float("nan"),
        "mean_B1_minus_B3_fixed_pair_s": float(cdf["delta"].mean()) if not cdf.empty else float("nan"),
        "wins_ties_losses_B1_minus_B3": _wtl(cdf["delta"].to_numpy()) if not cdf.empty else [0, 0, 0],
        "B3_vs_B2_median_fixed_pair_s": float(b3b2["delta"].median()) if not b3b2.empty else float("nan"),
        "B2_vs_B1_median_fixed_pair_s": float(b2b1["delta"].median()) if not b2b1.empty else float("nan"),
        "pair_coverage_pass_80pct": float(len(cdf) / planned_pairs) >= 0.80 if planned_pairs else False,
    }

    # --- Probe assignments from development_paths (full 144) ---
    paths = pd.read_csv(root / "results" / "stage4" / "development_paths.csv")
    assignments = paths[
        paths["dest_edge"].astype(str).isin(probe_dests)
        & (paths["departure_s"] == dep_probe)
        & paths["policy"].isin(["B1", "B3"])
        & (paths["k"] == 2)
        & paths["scenario"].isin(scenarios)
    ].copy()
    assignments["case_dest"] = assignments["dest_edge"].astype(str)

    probe_results = pd.read_csv(root / "results" / "stage4" / "probes" / "development" / "probe_results.csv")
    probe_plan = json.loads((root / "results" / "stage4" / "probes" / "development" / "probe_plan.json").read_text(encoding="utf-8"))
    stored_contrasts = pd.read_csv(root / "results" / "stage4" / "probes" / "development" / "probe_contrasts.csv")
    probe_summary = json.loads(
        (root / "results" / "stage4" / "probes" / "development" / "probe_summary.json").read_text(encoding="utf-8")
    )

    trip_by_key: dict[tuple, dict[str, Any]] = {}
    for _, r in probe_results.iterrows():
        trip_by_key[_join_key(r)] = r.to_dict()

    # Reconstruct all role rows
    recon_rows: list[dict[str, Any]] = []
    missing_keys: list[dict[str, Any]] = []
    for _, a in assignments.iterrows():
        key = _join_key(a)
        trip = trip_by_key.get(key)
        row = {k: a[k] for k in a.index if k != "cohort"}
        row["join_key"] = "|".join(str(x) for x in key)
        if trip is None:
            row["reconstructed"] = False
            missing_keys.append({"join_key": row["join_key"], "policy": row["policy"], "role": row["role"]})
            for col in (
                "duration_s",
                "depart_actual",
                "arrival_actual",
                "distance_km",
                "completed",
                "pred_time_s",
                "seq_time_s",
            ):
                row[col] = float("nan") if col != "completed" else False
        else:
            row["reconstructed"] = True
            for col in trip:
                if col not in row:
                    row[col] = trip[col]
            row["source_probe_id"] = trip.get("probe_id")
        if math.isfinite(float(row.get("depart_actual", float("nan")))):
            row["arrival_minus_requested_s"] = float(row["arrival_actual"]) - float(dep_probe)
            row["depart_delay_s"] = float(row["depart_actual"]) - float(dep_probe)
            row["late_departure"] = float(row["depart_actual"]) > float(dep_probe)
        else:
            row["arrival_minus_requested_s"] = float("nan")
            row["depart_delay_s"] = float("nan")
            row["late_departure"] = False
        recon_rows.append(row)

    rdf = pd.DataFrame(recon_rows)

    n_planned_assignments = len(assignments)
    n_unique_trips_plan = int(probe_plan.get("n", 0))
    n_unique_trips_results = len(probe_results)

    before_both_policies_complete = _count_cases_both_policies_both_roles(probe_results, "duration_s")
    after_policy_groups_both_roles = _count_policy_groups_both_roles(rdf[rdf["reconstructed"]], "duration_s")

    late_departures = int(
        (probe_results["depart_actual"] > probe_results["departure_s"]).sum()
    ) if "depart_actual" in probe_results.columns else 0

    # B3 groups with only one stored role in raw results (bug indicator)
    b3_single_role_groups = 0
    for (_d, _s), g in probe_results[probe_results["policy"] == "B3"].groupby(["case_dest", "scenario"]):
        roles = set(g["role"].astype(str))
        if len(roles) < 2:
            b3_single_role_groups += 1

    # Corrected contrasts
    contrast_rows: list[dict[str, Any]] = []
    for (dest, sc), _ in rdf.groupby(["case_dest", "scenario"]):
        g = rdf[(rdf["case_dest"] == dest) & (rdf["scenario"] == sc)]
        b1 = g[g["policy"] == "B1"]
        b3 = g[g["policy"] == "B3"]
        b1_dur = _worst_pair(b1, "duration_s")
        b3_dur = _worst_pair(b3, "duration_s")
        b1_arr = _worst_pair(b1, "arrival_minus_requested_s")
        b3_arr = _worst_pair(b3, "arrival_minus_requested_s")
        stored = stored_contrasts[(stored_contrasts["case_dest"].astype(str) == str(dest)) & (stored_contrasts["scenario"] == sc)]
        stored_delta = float(stored.iloc[0]["delta_B1_minus_B3"]) if not stored.empty else float("nan")
        row = {
            "case_dest": dest,
            "scenario": sc,
            "B1_worst_duration_s": b1_dur,
            "B3_worst_duration_s": b3_dur,
            "delta_B1_minus_B3_duration_s": b1_dur - b3_dur if math.isfinite(b1_dur) and math.isfinite(b3_dur) else float("nan"),
            "B1_worst_arrival_minus_requested_s": b1_arr,
            "B3_worst_arrival_minus_requested_s": b3_arr,
            "delta_B1_minus_B3_arrival_requested_s": b1_arr - b3_arr if math.isfinite(b1_arr) and math.isfinite(b3_arr) else float("nan"),
            "stored_stage4_delta_duration_s": stored_delta,
            "B1_success_15min": b1_dur <= deadline if math.isfinite(b1_dur) else False,
            "B3_success_15min": b3_dur <= deadline if math.isfinite(b3_dur) else False,
        }
        contrast_rows.append(row)

    cdf_probe = pd.DataFrame(contrast_rows)
    finite_dur = cdf_probe["delta_B1_minus_B3_duration_s"].replace([np.inf, -np.inf], np.nan).dropna()
    finite_arr = cdf_probe["delta_B1_minus_B3_arrival_requested_s"].replace([np.inf, -np.inf], np.nan).dropna()

    dur_stats = _stats(finite_dur.to_numpy())
    arr_stats = _stats(finite_arr.to_numpy())

    succ_b1 = float(cdf_probe["B1_success_15min"].mean()) if not cdf_probe.empty else 0.0
    succ_b3 = float(cdf_probe["B3_success_15min"].mean()) if not cdf_probe.empty else 0.0
    deadline_pp = (succ_b3 - succ_b1) * 100.0

    within_b1 = int((cdf_probe["B1_worst_duration_s"] <= deadline).sum())
    within_b3 = int((cdf_probe["B3_worst_duration_s"] <= deadline).sum())
    n_contrast_cases = len(cdf_probe)

    # Sequential vs microscopic on common finite subset
    case_probe = cases[
        (cases["departure_s"] == dep_probe)
        & (cases["k"] == 2)
        & cases["policy"].isin(["B1", "B3"])
        & cases["dest_edge"].astype(str).isin(probe_dests)
    ]
    seq_deltas: list[dict[str, Any]] = []
    for (dest, sc), _ in cdf_probe.groupby(["case_dest", "scenario"]):
        dest_s = str(dest)
        m = case_probe[
            (case_probe["dest_edge"].astype(str) == dest_s) & (case_probe["scenario"] == sc)
        ]
        b1 = m[m["policy"] == "B1"]
        b3 = m[m["policy"] == "B3"]
        if b1.empty or b3.empty:
            continue
        s1 = float(b1.iloc[0]["fixed_pair_worst_s"])
        s3 = float(b3.iloc[0]["fixed_pair_worst_s"])
        if not (math.isfinite(s1) and math.isfinite(s3)):
            continue
        pr = cdf_probe[(cdf_probe["case_dest"].astype(str) == dest_s) & (cdf_probe["scenario"] == sc)]
        if pr.empty:
            continue
        pr = pr.iloc[0]
        d_seq = s1 - s3
        d_dur = float(pr["delta_B1_minus_B3_duration_s"])
        d_arr = float(pr["delta_B1_minus_B3_arrival_requested_s"])
        if not math.isfinite(d_dur):
            continue
        agrees = (d_seq > 0) == (d_dur > 0) if d_seq != 0 or d_dur != 0 else d_seq == d_dur
        seq_deltas.append(
            {
                "case_dest": dest,
                "scenario": sc,
                "sequential_delta_s": d_seq,
                "microscopic_duration_delta_s": d_dur,
                "microscopic_arrival_requested_delta_s": d_arr,
                "sign_agreement_duration": agrees,
            }
        )

    sdf = pd.DataFrame(seq_deltas)
    sign_agree = float(sdf["sign_agreement_duration"].mean()) if not sdf.empty else float("nan")
    common_subset = {
        "n_cases_finite_sequential_and_microscopic": int(len(sdf)),
        "median_sequential_delta_s": float(sdf["sequential_delta_s"].median()) if not sdf.empty else float("nan"),
        "median_microscopic_duration_delta_s": float(sdf["microscopic_duration_delta_s"].median()) if not sdf.empty else float("nan"),
        "median_microscopic_arrival_requested_delta_s": float(sdf["microscopic_arrival_requested_delta_s"].median()) if not sdf.empty else float("nan"),
        "sign_agreement_fraction_duration": sign_agree,
        "sign_agreement_count": int(sdf["sign_agreement_duration"].sum()) if not sdf.empty else 0,
    }

    horizon = _horizon_audit()

    extreme_summary = json.loads(
        (root / "results" / "stage4" / "probes" / "extreme_diagnostic" / "extreme_probe_summary.json").read_text(encoding="utf-8")
    )
    extreme_contrasts = pd.read_csv(root / "results" / "stage4" / "probes" / "extreme_diagnostic" / "extreme_probe_contrasts.csv")
    stage3_dup = extreme_contrasts.groupby(["case_dest", "scenario"])["stage3_worst_s"].nunique()
    extreme_note = {
        "label": extreme_summary.get("label"),
        "n_cases": extreme_summary.get("n_cases"),
        "stage3_worst_s_identical_across_policies_per_case": int((stage3_dup == 1).sum()),
        "stage3_worst_s_differs_across_policies": int((stage3_dup > 1).sum()),
        "median_sumo_max_s": extreme_summary.get("median_sumo_max_s"),
        "median_stage3_worst_s": extreme_summary.get("median_stage3_worst_s"),
        "median_seq_max_s": extreme_summary.get("median_seq_max_s"),
        "interpretation": (
            "Extreme panel copies Stage-03 outcome-selected worst_s onto each policy row; "
            "SUMO and Stage-04 sequential max differ materially. Diagnostic only."
        ),
    }

    # Researcher reference targets (for diff reporting only — not used in computation)
    researcher_targets = {
        "gate_C": {
            "n_finite_paired": 314,
            "planned_pairs": 405,
            "pair_coverage_fraction": 314 / 405,
            "median_B1_minus_B3_fixed_pair_s": 75.5061,
            "wins_ties_losses": [237, 10, 67],
            "B3_vs_B2_median": 12.9060,
            "B2_vs_B1_median": 0.0,
        },
        "probe_corrected_duration": {
            "median_delta": -1.0,
            "mean_delta": 14.1667,
            "wins_ties_losses": [16, 2, 18],
            "n_contrasts": 36,
        },
        "probe_corrected_arrival_requested": {
            "median_delta": -6.5,
            "mean_delta": 6.0,
            "wins_ties_losses": [15, 2, 19],
        },
        "deadline_within_900s_per_policy": {"B1": 33, "B3": 35, "n_cases": 36},
        "common_subset_sequential_vs_microscopic": {
            "n": 26,
            "median_sequential_delta_s": 1.1694,
            "median_microscopic_duration_delta_s": -2.0,
            "median_arrival_requested_delta_s": -7.0,
            "sign_agreement": "17/26",
        },
        "late_departures_n": 78,
        "both_policies_both_roles_before_case_level": 24,
        "both_roles_after_policy_group_level": 72,
        "b3_single_role_bug_groups": 12,
        "n_planned_assignments": 144,
        "n_unique_simulated_trips": 132,
    }

    def _diff(actual: Any, target: Any, tol: float = 1e-4) -> dict[str, Any]:
        if isinstance(actual, (list, tuple)) and isinstance(target, (list, tuple)):
            match = len(actual) == len(target) and all(
                _diff(a, t, tol).get("match") for a, t in zip(actual, target)
            )
            return {"actual": actual, "target": target, "match": match}
        if isinstance(actual, float) or isinstance(target, float):
            a, t = float(actual), float(target)
            if math.isnan(a) and math.isnan(t):
                return {"actual": a, "target": t, "match": True}
            match = math.isfinite(a) and math.isfinite(t) and abs(a - t) <= max(tol, 1e-9 * abs(t))
            return {"actual": a, "target": t, "match": match, "delta": a - t if match is False else 0.0}
        return {"actual": actual, "target": target, "match": actual == target}

    diffs = {
        "gate_C_finite_pairs": _diff(gate_c["n_finite_paired"], researcher_targets["gate_C"]["n_finite_paired"]),
        "gate_C_median": _diff(gate_c["median_B1_minus_B3_fixed_pair_s"], researcher_targets["gate_C"]["median_B1_minus_B3_fixed_pair_s"], 1e-3),
        "gate_C_wtl": _diff(gate_c["wins_ties_losses_B1_minus_B3"], researcher_targets["gate_C"]["wins_ties_losses"]),
        "probe_median_duration": _diff(dur_stats["median"], researcher_targets["probe_corrected_duration"]["median_delta"], 0.05),
        "probe_wtl_duration": _diff(dur_stats["wins_ties_losses"], researcher_targets["probe_corrected_duration"]["wins_ties_losses"]),
        "probe_median_arrival_requested": _diff(arr_stats["median"], researcher_targets["probe_corrected_arrival_requested"]["median_delta"], 0.05),
        "common_subset_n": _diff(common_subset["n_cases_finite_sequential_and_microscopic"], researcher_targets["common_subset_sequential_vs_microscopic"]["n"]),
        "late_departures": _diff(late_departures, researcher_targets["late_departures_n"]),
        "both_policies_complete_before": _diff(
            before_both_policies_complete, researcher_targets["both_policies_both_roles_before_case_level"]
        ),
        "both_roles_after_policy_groups": _diff(
            after_policy_groups_both_roles, researcher_targets["both_roles_after_policy_group_level"]
        ),
    }

    join_diagnostics = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "join_key_fields": ["case_dest", "scenario", "departure_s", "site_id", "path_hash"],
        "n_planned_role_assignments": n_planned_assignments,
        "n_probe_plan_trips": n_unique_trips_plan,
        "n_probe_results_rows": n_unique_trips_results,
        "n_reconstructed_rows": int(rdf["reconstructed"].sum()),
        "n_missing_trip_after_join": len(missing_keys),
        "missing_trip_sample": missing_keys[:20],
        "cases_both_policies_both_roles_before_reconstruction": before_both_policies_complete,
        "policy_role_groups_both_roles_after_reconstruction": after_policy_groups_both_roles,
        "b3_case_scenario_groups_single_stored_role_in_raw_results": b3_single_role_groups,
        "n_late_departures_depart_actual_gt_requested": late_departures,
        "depart_delay_s_min_max_among_reconstructed_trips": [
            float(rdf["depart_delay_s"].min(skipna=True)) if rdf["depart_delay_s"].notna().any() else None,
            float(rdf["depart_delay_s"].max(skipna=True)) if rdf["depart_delay_s"].notna().any() else None,
        ],
        "n_late_departures_note": "Counted on 132 unique probe_results rows (depart_actual > departure_s)",
        "stored_stage4_probe_summary_median_duration_delta": probe_summary.get("median_B1_minus_B3_worst_s"),
        "stored_stage4_probe_wtl": probe_summary.get("wins_ties_losses"),
    }

    summary = {
        "status": "ok",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "gate_C": gate_c,
        "probe_panel": {
            "departure_s": dep_probe,
            "n_destinations": len(probe_dests),
            "n_case_dest_scenario_contrasts": n_contrast_cases,
            "corrected_duration_delta": dur_stats,
            "corrected_arrival_requested_delta": arr_stats,
            "deadline_success_rate_B1": succ_b1,
            "deadline_success_rate_B3": succ_b3,
            "deadline_success_pp_B3_minus_B1": deadline_pp,
            "deadline_within_900s_counts": {"B1": within_b1, "B3": within_b3, "n_cases": n_contrast_cases},
            "stored_stage4_contrast_median_delta_s": float(stored_contrasts["delta_B1_minus_B3"].median()),
            "stored_stage4_contrast_wtl": _wtl(stored_contrasts["delta_B1_minus_B3"].to_numpy()),
        },
        "sequential_vs_microscopic_common_subset": common_subset,
        "horizon_metadata": horizon,
        "extreme_panel": extreme_note,
        "researcher_reproduction_diffs": diffs,
    }

    cdf_probe.to_csv(out_dir / "corrected_probe_contrasts.csv", index=False)
    atomic_write_json(out_dir / "historical_audit_summary.json", summary)
    atomic_write_json(out_dir / "join_diagnostics.json", join_diagnostics)

    _write_report(report_dir / "RESEARCHER_AUDIT_REPRODUCTION.md", summary, join_diagnostics, diffs, researcher_targets)
    return summary


def _write_report(
    path: Path,
    summary: dict[str, Any],
    join: dict[str, Any],
    diffs: dict[str, Any],
    targets: dict[str, Any],
) -> None:
    gc = summary["gate_C"]
    pp = summary["probe_panel"]
    cs = summary["sequential_vs_microscopic_common_subset"]
    hz = summary["horizon_metadata"]
    ex = summary["extreme_panel"]
    dur = pp["corrected_duration_delta"]
    arr = pp["corrected_arrival_requested_delta"]

    lines = [
        "# Stage 04 researcher historical audit — independent reproduction",
        "",
        f"Generated UTC: `{summary['generated_utc']}`",
        "",
        "Artifacts: `results/stage4/development_cases.csv`, `development_paths.csv`, "
        "`probes/development/{probe_results,probe_contrasts,probe_plan}.json/csv`, "
        "simulation metas, `extreme_probe_summary.json`. "
        "Machine-readable outputs: `results/stage5/historical_audit/`.",
        "",
        "## 1. Gate C (development k=2 sequential fixed-pair)",
        "",
        f"| Metric | Reproduced | Researcher target |",
        f"|--------|------------|-------------------|",
        f"| Finite B1/B3 pairs | **{gc['n_finite_paired']}/{gc['planned_pairs']}** ({100*gc['pair_coverage_fraction']:.4f}%) | 314/405 (77.5309%) |",
        f"| Median B1−B3 (s) | **{gc['median_B1_minus_B3_fixed_pair_s']:.6f}** | 75.5061 |",
        f"| W/T/L | **{gc['wins_ties_losses_B1_minus_B3']}** | [237, 10, 67] |",
        f"| B3 vs B2 median (s) | **{gc['B3_vs_B2_median_fixed_pair_s']:.6f}** | 12.9060 |",
        f"| B2 vs B1 median (s) | **{gc['B2_vs_B1_median_fixed_pair_s']:.6f}** | 0.0 |",
        "",
        f"Pair coverage ≥80%: **{gc['pair_coverage_pass_80pct']}** (Gate C fail unchanged if median/coverage criteria unmet).",
        "",
        "## 2. Microscopic probe panel (12 dest × 3 regimes, dep=1500 s)",
        "",
        "### Join and role recovery",
        "",
        f"- Planned role assignments (paths): **{join['n_planned_role_assignments']}** (researcher: 144)",
        f"- Unique SUMO trips in plan/results: **{join['n_probe_plan_trips']}** / **{join['n_probe_results_rows']}** (researcher: 132)",
        f"- Join key: `(case_dest, scenario, departure_s, site_id, path_hash)` — not policy alone",
        f"- Reconstructed trip rows: **{join['n_reconstructed_rows']}**; missing after join: **{join['n_missing_trip_after_join']}**",
        f"- Cases (dest×scenario) with **both policies** each having both roles **before** join (raw results): **{join['cases_both_policies_both_roles_before_reconstruction']}** / 36 (target 24)",
        f"- Policy×case groups with both roles **after** reconstruction: **{join['policy_role_groups_both_roles_after_reconstruction']}** (target 72 = 36×2)",
        f"- B3 groups with only one stored role in raw results: **{join['b3_case_scenario_groups_single_stored_role_in_raw_results']}** (target 12)",
        f"- Late departures (`depart_actual` > requested): **{join['n_late_departures_depart_actual_gt_requested']}** (target 78)",
        "",
        "### Corrected B1−B3 worst fixed-pair (rejoined roles)",
        "",
        "**Trip duration** (max of primary/secondary `duration_s`):",
        f"- Median **{dur['median']:.4f}** s; mean **{dur['mean']:.4f}** s; W/T/L **{dur['wins_ties_losses']}** (target median −1.0, W/T/L [16,2,18])",
        "",
        "**Arrival minus requested** (max of `arrival_actual − departure_s` per role):",
        f"- Median **{arr['median']:.4f}** s; mean **{arr['mean']:.4f}** s; W/T/L **{arr['wins_ties_losses']}** (target median −6.5, W/T/L [15,2,19])",
        "",
        f"15‑min deadline success: B1 **{pp['deadline_within_900s_counts']['B1']}/{pp['deadline_within_900s_counts']['n_cases']}**, "
        f"B3 **{pp['deadline_within_900s_counts']['B3']}/{pp['deadline_within_900s_counts']['n_cases']}** "
        f"(target 33/36 and 35/36).",
        "",
        "Superseded Stage 04 stored contrasts (`probe_contrasts.csv` / `probe_summary.json`): "
        f"median Δ **{pp['stored_stage4_contrast_median_delta_s']:.4f}** s, W/T/L **{pp['stored_stage4_contrast_wtl']}** "
        f"(reported +1 s / 18-0-18 — artifact of deduplicated routes and `worst()` on incomplete pairs).",
        "",
        "## 3. Common subset: sequential vs microscopic (finite sequential B1/B3)",
        "",
        f"- Cases with both finite sequential and reconstructed microscopic contrasts: **{cs['n_cases_finite_sequential_and_microscopic']}** (target 26)",
        f"- Median sequential Δ (B1−B3): **{cs['median_sequential_delta_s']:.4f}** s (target +1.1694)",
        f"- Median microscopic duration Δ: **{cs['median_microscopic_duration_delta_s']:.4f}** s (target −2.0)",
        f"- Median microscopic arrival−requested Δ: **{cs['median_microscopic_arrival_requested_delta_s']:.4f}** s (target −7.0)",
        f"- Sign agreement (duration): **{cs['sign_agreement_count']}/{cs['n_cases_finite_sequential_and_microscopic']}** "
        f"({100*cs['sign_agreement_fraction_duration']:.2f}%)" if cs['n_cases_finite_sequential_and_microscopic'] else "-",
        "",
        "Do not compare Gate C median (~75 s over 314 development pairs) with the 36-probe microscopic median; cohorts differ.",
        "",
        "## 4. Horizon metadata (configured vs parsed edgeData)",
        "",
        f"Configured `total_horizon_s`: **{hz['configured_total_horizon_s']}** (run summaries report `end_s=7200`).",
        "",
        "| Scenario | `cost.horizon_end_s()` | Last bin begin | Cases `horizon_s` | `run_summary.end_s` |",
        "|----------|------------------------|----------------|-------------------|---------------------|",
    ]
    for sc, row in hz["by_scenario"].items():
        eff = row["effective_horizon_used_in_cases_s"]
        eff_s = eff if isinstance(eff, (int, float)) else (eff[0] if len(eff) == 1 else eff)
        lines.append(
            f"| {sc} | {row['parsed_horizon_end_s']:.1f} | {row['last_bin_begin_s']:.0f} | {eff_s} | {row['run_summary_end_s']} |"
        )
    lines.extend(
        [
            "",
            "Development replay uses `min(7200, horizon_end_s())`; sparse parser/`horizon_s` in cases reflect **observed** cost coverage, not SUMO wall clock alone.",
            "",
            "## 5. Extreme diagnostic panel",
            "",
            f"- {ex['interpretation']}",
            f"- Cases with identical `stage3_worst_s` on B1 and B3 rows: **{ex['stage3_worst_s_identical_across_policies_per_case']}/{ex['n_cases']}**",
            f"- Median SUMO max **{ex['median_sumo_max_s']}** s vs Stage‑03 worst **{ex['median_stage3_worst_s']:.2f}** s vs Stage‑04 seq max **{ex['median_seq_max_s']:.2f}** s",
            "",
            "## Reproduction deltas",
            "",
        ]
    )
    for name, d in diffs.items():
        flag = "OK" if d.get("match") else "**DIFF**"
        lines.append(f"- `{name}`: {flag} — actual `{d.get('actual')}`, target `{d.get('target')}`" + (f", Δ={d.get('delta'):.6g}" if "delta" in d else ""))
    lines.append("")
    lines.append("All mismatches are reported without forcing Stage 04 files to match researcher rounding.")
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    run_historical_audit()