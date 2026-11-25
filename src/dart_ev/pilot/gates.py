"""G1-G6 gate calculations from actual artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.data.audit import run_data_audit
from dart_ev.paths import config_path, project_root, results_dir
from dart_ev.util.atomic_io import atomic_write_json


def _gate_g1(audit: dict[str, Any], sim_dir: Path) -> dict[str, Any]:
    checks = dict(audit.get("G1_checks", {}))
    sim_ok = 0
    for name in ("normal", "rush_hour", "night", "friday_prayer", "ramadan_iftar"):
        summary = sim_dir / name / "run_summary.json"
        checks[f"sim_{name}_ok"] = summary.is_file() and json.loads(summary.read_text()).get("status") == "ok"
        sim_ok += int(checks[f"sim_{name}_ok"])
    checks["traffic_workbook_ok"] = audit.get("traffic_workbook", {}).get("status") == "ok"
    passed = bool(checks.get("five_scenarios_present")) and bool(checks.get("network_file_present")) and (
        sim_ok >= 3 or all(checks.get(f"sim_{s}_ok", False) for s in ("normal", "rush_hour", "night"))
    )
    return {
        "gate": "G1",
        "passed": passed,
        "numerator": int(sum(bool(v) for v in checks.values())),
        "denominator": len(checks),
        "evidence": ["reports/DATA_AUDIT.json", "results/stage1/simulations/*/run_summary.json"],
        "details": checks,
    }


def _gate_g2(sites_df: pd.DataFrame, outcomes: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    min_sites = int(cfg.get("gates", {}).get("G2_min_sites", 3))
    if not sites_df.empty:
        if "snap_status" in sites_df.columns:
            prim = sites_df[sites_df["snap_status"] == "ok"]
        elif "inclusion_primary" in sites_df.columns:
            prim = sites_df[sites_df["inclusion_primary"] == True]  # noqa: E712
        else:
            prim = sites_df
        n_sites = prim["canonical_id"].nunique() if "canonical_id" in prim.columns else len(prim)
    else:
        n_sites = 0
    frac_req = float(cfg.get("gates", {}).get("G2_continuation_coverage_fraction", 0.8))
    if outcomes.empty or "Ak_kwh" not in outcomes:
        coverage = 0.0
        numer_cov = 0
        denom_cov = 0
    else:
        ok = outcomes[outcomes["status"] == "ok"].copy()
        denom_cov = ok["od_id"].nunique() if not ok.empty else 0
        finite = ok[np.isfinite(ok["Ak_kwh"]) & (ok["Ak_kwh"] < np.inf)]
        by_dest = finite.groupby("od_id")["Ak_kwh"].apply(lambda s: (s < np.inf).any())
        numer_cov = int(by_dest.sum())
        coverage = numer_cov / denom_cov if denom_cov else 0.0
    passed = n_sites >= min_sites and coverage >= frac_req
    return {
        "gate": "G2",
        "passed": passed,
        "numerator_sites": int(n_sites),
        "denominator_sites_min": min_sites,
        "continuation_coverage_numerator": numer_cov,
        "continuation_coverage_denominator": denom_cov,
        "continuation_coverage_fraction": coverage,
        "denominator_coverage_target": frac_req,
        "evidence": "datasets/charging_stations/processed/sites_primary_snapped.csv",
    }


def _gate_g3(outcomes: pd.DataFrame, sample_path: Path, energy_val: Path, cfg: dict) -> dict[str, Any]:
    min_od = int(cfg.get("sampling", {}).get("minimum_od_pairs", 60))
    ods = 0
    if sample_path.is_file():
        data = json.loads(sample_path.read_text(encoding="utf-8"))
        ods = int(data.get("selected_count", 0))
    if outcomes.empty:
        replay_frac = 0.0
        numer = 0
        denom = 0
    else:
        denom = len(outcomes)
        numer = int((outcomes["status"] == "ok").sum())
        replay_frac = numer / denom if denom else 0.0
    energy_ok = energy_val.is_file() and json.loads(energy_val.read_text()).get("status") == "ok"
    passed = ods >= min_od and replay_frac >= 0.8 and energy_ok
    return {
        "gate": "G3",
        "passed": passed,
        "numerator_ods": ods,
        "denominator_ods_min": min_od,
        "replay_ok_numerator": numer,
        "replay_ok_denominator": denom,
        "replay_ok_fraction": replay_frac,
        "energy_validation_ok": energy_ok,
        "denominator_replay_target": 0.8,
        "evidence": [str(sample_path), "results/stage1/energy/validation.json"],
    }


def _gate_g4(outcomes: pd.DataFrame, energy_val: Path, cfg: dict) -> dict[str, Any]:
    od_frac_req = float(cfg.get("gates", {}).get("G4_od_fraction", 0.2))
    tt_req = float(cfg.get("gates", {}).get("G4_tt_diff_fraction", 0.1))
    if outcomes.empty or "travel_time_s" not in outcomes:
        return {"gate": "G4", "passed": False, "tt_numerator": 0, "tt_denominator": 0, "evidence": "pilot_outcomes.csv"}
    primary = cfg.get("vehicles", {}).get("primary_profile")
    sub = outcomes[(outcomes["profile"] == primary) & (outcomes["policy"] == "T") & (outcomes["k"] == 2)]
    pivot = sub.pivot_table(index="od_id", columns="scenario", values="travel_time_s", aggfunc="mean")
    counts = 0
    denom = len(pivot)
    for _, row in pivot.iterrows():
        vals = row.dropna().values
        if len(vals) < 2:
            continue
        base = np.min(vals)
        if base <= 0:
            continue
        if (np.max(vals) - np.min(vals)) / base >= tt_req:
            counts += 1
    tt_pass = (counts / denom) >= od_frac_req if denom else False
    energy_pass = False
    med_diff = None
    probe_mae = None
    epath = energy_val if energy_val.is_file() else results_dir() / "energy_validation.json"
    if epath.is_file():
        ev = json.loads(epath.read_text())
        probe_mae = ev.get("holdout_metrics", {}).get("mae_kwh")
    if "route_energy_kwh" in sub.columns:
        piv_e = sub.pivot_table(index="od_id", columns="scenario", values="route_energy_kwh", aggfunc="mean")
        diffs = []
        for _, row in piv_e.iterrows():
            vals = row.dropna().values
            if len(vals) >= 2:
                diffs.append(float(np.max(vals) - np.min(vals)))
        if diffs:
            med_diff = float(np.median(diffs))
            usable = float(load_profiles_usable(cfg))
            energy_pass = med_diff >= float(cfg["gates"]["G4_energy_median_kwh"]) or (
                (med_diff / usable) * 100 >= float(cfg["gates"]["G4_energy_soc_pp"])
            )
    # Supplement with independent probe between-regime spread if available
    probe_csv = results_dir() / "energy" / "probe_results.csv"
    if probe_csv.is_file() and not energy_pass:
        pdf = pd.read_csv(probe_csv)
        if "probe_energy_kwh" in pdf and "scenario" in pdf:
            piv_p = pdf.pivot_table(index="probe_id", columns="scenario", values="probe_energy_kwh", aggfunc="mean")
            pdiffs = []
            for _, row in piv_p.iterrows():
                vals = row.dropna().values
                if len(vals) >= 2:
                    pdiffs.append(float(np.max(vals) - np.min(vals)))
            if pdiffs:
                pmd = float(np.median(pdiffs))
                usable = float(load_profiles_usable(cfg))
                energy_pass = pmd >= float(cfg["gates"]["G4_energy_median_kwh"]) or (
                    (pmd / usable) * 100 >= float(cfg["gates"]["G4_energy_soc_pp"])
                )
                med_diff = pmd
    return {
        "gate": "G4",
        "passed": bool(tt_pass and energy_pass),
        "tt_numerator": counts,
        "tt_denominator": denom,
        "energy_median_between_regime_kwh": med_diff,
        "probe_validation_mae_kwh": probe_mae,
        "evidence": ["results/stage1/pilot_outcomes.csv", "results/stage1/energy/validation.json"],
    }


def load_profiles_usable(cfg: dict) -> float:
    from dart_ev.data.vehicles import load_profiles

    pid = cfg.get("vehicles", {}).get("primary_profile")
    return float(load_profiles()["profiles"][pid]["usable_capacity_kwh"])


def _gate_g5(outcomes: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    thr = float(cfg.get("gates", {}).get("G5_a2_minus_a1_kwh", 0.25))
    frac_req = float(cfg.get("gates", {}).get("G5_destination_fraction", 0.2))
    if outcomes.empty or "A2_minus_A1_kwh" not in outcomes:
        return {"gate": "G5", "passed": False, "numerator": 0, "denominator": 0}
    sub = outcomes[(outcomes["k"] == 2) & outcomes["A2_minus_A1_kwh"].notna()]
    dest = sub.groupby("od_id")["A2_minus_A1_kwh"].max()
    dest = dest.replace([np.inf, -np.inf], np.nan).dropna()
    numer = int((dest >= thr).sum())
    denom = max(len(dest), 1)
    passed = (numer / denom) >= frac_req if denom else False
    return {
        "gate": "G5",
        "passed": passed,
        "numerator": numer,
        "denominator": denom,
        "threshold_kwh": thr,
        "evidence": "results/stage1/pilot_outcomes.csv",
    }


def _gate_g6(outcomes: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    if outcomes.empty:
        return {"gate": "G6", "passed": False, "numerator": 0, "denominator": 0}
    primary = cfg.get("vehicles", {}).get("primary_profile")
    sub = outcomes[(outcomes["profile"] == primary) & (outcomes["k"] == 2)]
    tt_cap = float(cfg.get("gates", {}).get("G6_time_penalty_fraction", 0.10))
    soc_req = float(cfg.get("gates", {}).get("G6_soc_reduction_pp", 1.0))
    od_frac_req = float(cfg.get("gates", {}).get("G6_od_fraction", 0.10))
    numer = 0
    ods = sub["od_id"].unique()
    denom = len(ods)
    for od in ods:
        rows = sub[sub["od_id"] == od]
        t_rows = rows[rows["policy"] == "T"]
        f_rows = rows[rows["policy"] == "F"]
        if t_rows.empty or f_rows.empty:
            continue
        best_t = t_rows.loc[t_rows["Qk_soc_percent"].idxmin()]
        best_f = f_rows.loc[f_rows["Qk_soc_percent"].idxmin()]
        soc_gain = best_t["Qk_soc_percent"] - best_f["Qk_soc_percent"]
        if soc_gain >= soc_req and best_f["travel_time_s"] <= best_t["travel_time_s"] * (1 + tt_cap):
            numer += 1
    passed = (numer / denom) >= od_frac_req if denom else False
    return {
        "gate": "G6",
        "passed": passed,
        "numerator": numer,
        "denominator": denom,
        "evidence": "results/stage1/pilot_outcomes.csv",
    }


def compute_gates(force: bool = False) -> dict[str, Any]:
    out = project_root() / "reports" / "OPPORTUNITY_AUDIT.json"
    if out.is_file() and not force:
        return json.loads(out.read_text(encoding="utf-8"))

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    audit = run_data_audit(force=False)
    outcomes_path = results_dir() / "pilot_outcomes.csv"
    outcomes = pd.read_csv(outcomes_path) if outcomes_path.is_file() else pd.DataFrame()
    sites_path = project_root() / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    if not sites_path.is_file():
        sites_path = project_root() / "datasets" / "charging_stations" / "processed" / "sites_primary.csv"
    sites = pd.read_csv(sites_path) if sites_path.is_file() else pd.DataFrame()
    sample_path = results_dir() / "pilot_od_sample.json"
    energy_val = results_dir() / "energy" / "validation.json"
    sim_dir = results_dir() / "simulations"

    gates = [
        _gate_g1(audit, sim_dir),
        _gate_g2(sites, outcomes, cfg),
        _gate_g3(outcomes, sample_path, energy_val, cfg),
        _gate_g4(outcomes, energy_val, cfg),
        _gate_g5(outcomes, cfg),
        _gate_g6(outcomes, cfg),
    ]
    g1g3 = all(g["passed"] for g in gates[:3])
    # Prompt 01: GO only if G1–G3 hold and G4–G6 jointly support traffic-dependent
    # resilience + actionable same-k route choice. Spatial-only (e.g. G5) → REVISE.
    g4g6_all = all(g["passed"] for g in gates[3:])
    g4g6_any = any(g["passed"] for g in gates[3:])
    if g1g3 and g4g6_all:
        verdict = "GO"
    elif g1g3 and g4g6_any:
        verdict = "REVISE"
    elif g1g3:
        verdict = "REVISE"
    elif gates[0]["passed"]:
        verdict = "NO-GO"
    else:
        verdict = "BLOCKED"

    payload = {
        "verdict": verdict,
        "gates": gates,
        "computed_from_artifacts": True,
        "notes": "Thresholds fixed in configs/stage1.yaml; numerators from local files only. GO requires G1–G3 and all of G4–G6.",
        "verdict_rationale": (
            "GO needs joint G4–G6; spatial-only or weak actionable headroom yields REVISE."
            if verdict == "REVISE"
            else ""
        ),
    }
    atomic_write_json(out, payload)
    atomic_write_json(results_dir() / "gates_copy.json", payload)
    return payload