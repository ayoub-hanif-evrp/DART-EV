"""Corrected G1–G6 gate calculations (Stage 2). Preserves Stage 01 artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.data.audit import run_data_audit
from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json


def _load_cfg(stage: str = "stage2") -> dict[str, Any]:
    path = project_root() / "configs" / f"{stage}.yaml"
    if not path.is_file():
        path = project_root() / "configs" / "stage1.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def gate_g1_v2(audit: dict[str, Any], sim_dir: Path) -> dict[str, Any]:
    checks: dict[str, Any] = dict(audit.get("G1_checks", {}))
    scenarios = ["normal", "rush_hour", "night", "friday_prayer", "ramadan_iftar"]
    for name in scenarios:
        summary = sim_dir / name / "run_summary.json"
        ok = summary.is_file() and json.loads(summary.read_text(encoding="utf-8")).get("status") == "ok"
        checks[f"sim_{name}_ok"] = ok
    wb = audit.get("traffic_workbook", {})
    checks["traffic_workbook_ok"] = wb.get("status") == "ok"
    # Require ALL five simulations + workbook + network
    required = ["five_scenarios_present", "network_file_present", "traffic_workbook_ok"] + [
        f"sim_{s}_ok" for s in scenarios
    ]
    for r in required:
        checks.setdefault(r, False)
    passed = all(bool(checks.get(r)) for r in required)
    return {
        "gate": "G1",
        "version": "v2",
        "passed": passed,
        "numerator": int(sum(bool(checks.get(r)) for r in required)),
        "denominator": len(required),
        "required_checks": required,
        "details": checks,
        "evidence": ["reports/DATA_AUDIT.json", "results/stage1/simulations/*/run_summary.json"],
    }


def gate_g2_v2(sites_df: pd.DataFrame, outcomes: pd.DataFrame, cfg: dict, sample_ods: list[str]) -> dict[str, Any]:
    min_sites = int(cfg.get("gates", {}).get("G2_min_sites", 3))
    frac_req = float(cfg.get("gates", {}).get("G2_continuation_coverage_fraction", 0.8))
    # Count profile-filtered compatible sites for primary conservative case
    try:
        from dart_ev.data.site_filter import load_sites_for_profile

        primary = cfg.get("vehicles", {}).get("primary_profile", "dacia_spring_representative")
        inv = str(cfg.get("charging", {}).get("inventory_version", "stage2_partial_v1"))
        filtered = load_sites_for_profile(primary, conservative=True, inventory_version=inv)
        n_sites = len({s.get("canonical_id") for s in filtered})
    except Exception:
        if not sites_df.empty:
            if "snap_status" in sites_df.columns:
                prim = sites_df[sites_df["snap_status"] == "ok"]
            else:
                prim = sites_df
            n_sites = prim["canonical_id"].nunique() if "canonical_id" in prim.columns else len(prim)
        else:
            n_sites = 0

    # Denominator = all development ODs in sample (not only ok outcomes)
    denom_cov = len(sample_ods)
    numer_cov = 0
    if not outcomes.empty and "Ak_kwh" in outcomes.columns and denom_cov:
        # Prefer k=2 rows; OD has finite A2 continuation witness somewhere
        sub = outcomes.copy()
        if "k" in sub.columns:
            sub = sub[sub["k"] == 2]
        for od in sample_ods:
            od_rows = sub[sub["od_id"] == od] if "od_id" in sub.columns else sub.iloc[0:0]
            if od_rows.empty:
                continue
            ak = od_rows["Ak_kwh"].replace([np.inf, -np.inf], np.nan)
            if ak.notna().any() and (ak < np.inf).any():
                # finite Ak means k sites reachable under some evaluated case
                finite = ak.dropna()
                if len(finite) and np.isfinite(finite.max()):
                    numer_cov += 1
        # Stronger: require finite A2 for k=2 (two sites)
        numer_cov = 0
        for od in sample_ods:
            od_rows = sub[sub["od_id"] == od]
            if od_rows.empty:
                continue
            a2 = od_rows.get("A2_kwh")
            if a2 is None:
                continue
            vals = pd.to_numeric(a2, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if len(vals) and (vals < np.inf).any():
                numer_cov += 1
    coverage = numer_cov / denom_cov if denom_cov else 0.0
    passed = n_sites >= min_sites and coverage >= frac_req
    return {
        "gate": "G2",
        "version": "v2",
        "passed": passed,
        "numerator_sites": int(n_sites),
        "denominator_sites_min": min_sites,
        "continuation_coverage_numerator": numer_cov,
        "continuation_coverage_denominator": denom_cov,
        "continuation_coverage_fraction": coverage,
        "denominator_coverage_target": frac_req,
        "note": "Coverage denom = all development ODs; requires finite A2 under k=2.",
        "evidence": "datasets/charging_stations/processed/sites_primary_snapped.csv",
    }


def gate_g3_v2(
    outcomes: pd.DataFrame,
    sample_path: Path,
    energy_val: Path,
    independent_replay: dict[str, Any] | None,
    cfg: dict,
) -> dict[str, Any]:
    min_od = 60
    ods = 0
    if sample_path.is_file():
        data = json.loads(sample_path.read_text(encoding="utf-8"))
        ods = int(data.get("selected_count", 0))
    energy_ok = energy_val.is_file() and json.loads(energy_val.read_text(encoding="utf-8")).get("status") == "ok"

    # Independent replay match rate (not status==ok)
    numer = denom = 0
    replay_frac = 0.0
    if independent_replay:
        denom = int(independent_replay.get("compared_rows", 0))
        numer = int(independent_replay.get("match_rows", 0))
        replay_frac = numer / denom if denom else 0.0
        replay_source = "independent_key_join"
    else:
        # Fallback: do not claim independent verification
        denom = int(len(outcomes)) if not outcomes.empty else 0
        numer = 0
        replay_frac = 0.0
        replay_source = "missing_independent_replay"

    passed = ods >= min_od and replay_frac >= 0.8 and energy_ok and denom > 0
    return {
        "gate": "G3",
        "version": "v2",
        "passed": passed,
        "numerator_ods": ods,
        "denominator_ods_min": min_od,
        "independent_replay_numerator": numer,
        "independent_replay_denominator": denom,
        "independent_replay_fraction": replay_frac,
        "replay_source": replay_source,
        "energy_validation_ok": energy_ok,
        "note": "G3 no longer counts status==ok as independent replay.",
        "evidence": [str(sample_path), str(energy_val)],
    }


def gate_g4_v2(outcomes: pd.DataFrame, energy_val: Path, cfg: dict) -> dict[str, Any]:
    gates = cfg.get("gates", {})
    od_frac_req = float(gates.get("G4_od_tt_fraction", gates.get("G4_od_fraction", 0.2)))
    tt_req = float(gates.get("G4_tt_diff_fraction", 0.1))
    e_thr = float(gates.get("G4_energy_median_kwh", 0.2))
    e_pp = float(gates.get("G4_energy_soc_pp", 0.75))
    require_gt_mae = bool(gates.get("G4_require_energy_gt_mae", True))

    if outcomes.empty:
        return {"gate": "G4", "version": "v2", "passed": False, "tt_numerator": 0, "tt_denominator": 0}

    primary = cfg.get("vehicles", {}).get("primary_profile")
    # Fixed geometry: policy S free-flow route replayed under each regime (matched path_id if present)
    sub = outcomes[(outcomes.get("profile") == primary) if "profile" in outcomes else True]
    if "policy" in sub.columns:
        # Prefer S; if Stage2 outcomes use policy S with realized eval columns
        s_rows = sub[sub["policy"] == "S"] if (sub["policy"] == "S").any() else sub[sub["policy"] == "T"]
    else:
        s_rows = sub

    # Travel-time: for each OD, compare matched departure across scenarios on same path_id if available
    counts = 0
    ods = sorted(s_rows["od_id"].dropna().unique()) if "od_id" in s_rows else []
    denom = len(ods)
    for od in ods:
        od_df = s_rows[s_rows["od_id"] == od]
        # Aggregate by scenario using median across departures for fixed geometry group
        if "path_id" in od_df.columns and od_df["path_id"].nunique() >= 1:
            # Use the most common S path across scenarios for this OD
            path = od_df["path_id"].mode().iloc[0]
            od_df = od_df[od_df["path_id"] == path]
        piv = od_df.groupby("scenario")["travel_time_s"].median()
        vals = piv.dropna().values
        if len(vals) < 2:
            continue
        base = float(np.min(vals))
        if base <= 0:
            continue
        if (float(np.max(vals)) - base) / base >= tt_req:
            counts += 1
    tt_pass = (counts / denom) >= od_frac_req if denom else False

    probe_mae = None
    if energy_val.is_file():
        ev = json.loads(energy_val.read_text(encoding="utf-8"))
        probe_mae = (ev.get("holdout_metrics") or {}).get("mae_kwh")
        if probe_mae is None:
            # Stage2 validation_v2 may store Stage01 MAE under aux_sensitivity
            probe_mae = (
                (ev.get("aux_sensitivity") or {}).get("primary_paux0", {}).get("holdout_mae_stage1")
                or ev.get("primary_surrogate", {}).get("holdout_mae_stage1")
            )
    if probe_mae is None:
        s1 = project_root() / "results" / "stage1" / "energy" / "validation.json"
        if s1.is_file():
            probe_mae = json.loads(s1.read_text(encoding="utf-8")).get("holdout_metrics", {}).get("mae_kwh")

    # Energy: fixed-geometry between-regime differences
    med_diff = None
    energy_pass = False
    energy_inconclusive = False
    if "route_energy_kwh" in s_rows.columns:
        diffs = []
        for od in ods:
            od_df = s_rows[s_rows["od_id"] == od]
            if "path_id" in od_df.columns and not od_df.empty:
                path = od_df["path_id"].mode().iloc[0]
                od_df = od_df[od_df["path_id"] == path]
            piv = od_df.groupby("scenario")["route_energy_kwh"].median()
            vals = piv.dropna().values
            if len(vals) >= 2:
                diffs.append(float(np.max(vals) - np.min(vals)))
        if diffs:
            med_diff = float(np.median(diffs))
            from dart_ev.pilot.gates import load_profiles_usable

            usable = float(load_profiles_usable(cfg))
            raw_pass = med_diff >= e_thr or ((med_diff / usable) * 100 >= e_pp)
            if require_gt_mae and probe_mae is not None and med_diff < float(probe_mae):
                energy_pass = False
                energy_inconclusive = True
            else:
                energy_pass = bool(raw_pass)

    tt_only = {"gate": "G4_tt", "passed": tt_pass, "numerator": counts, "denominator": denom}
    energy_gate = {
        "gate": "G4_energy",
        "passed": energy_pass,
        "inconclusive_vs_mae": energy_inconclusive,
        "median_between_regime_kwh": med_diff,
        "probe_mae_kwh": probe_mae,
    }
    return {
        "gate": "G4",
        "version": "v2",
        "passed": bool(tt_pass and energy_pass),
        "tt_numerator": counts,
        "tt_denominator": denom,
        "tt_fraction_required": od_frac_req,
        "energy_median_between_regime_kwh": med_diff,
        "probe_validation_mae_kwh": probe_mae,
        "components": [tt_only, energy_gate],
        "config_key_used": "G4_od_tt_fraction",
        "note": "Fixed-geometry matched S (fallback T); energy must exceed holdout MAE when require_gt_mae.",
        "evidence": ["results/stage2/pilot_outcomes.csv", str(energy_val)],
    }


def gate_g5_v2(outcomes: pd.DataFrame, cfg: dict, sample_ods: list[str]) -> dict[str, Any]:
    thr = float(cfg.get("gates", {}).get("G5_a2_minus_a1_kwh", 0.25))
    frac_req = float(cfg.get("gates", {}).get("G5_destination_fraction", 0.2))
    if outcomes.empty or "A2_minus_A1_kwh" not in outcomes.columns:
        return {"gate": "G5", "version": "v2", "passed": False, "numerator": 0, "denominator": len(sample_ods)}
    sub = outcomes[outcomes["k"] == 2] if "k" in outcomes.columns else outcomes
    # Unique destinations = development ODs; median across matched conditions
    numer = 0
    denom = len(sample_ods)
    for od in sample_ods:
        od_rows = sub[sub["od_id"] == od]
        vals = pd.to_numeric(od_rows["A2_minus_A1_kwh"], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        if vals.empty:
            continue
        if float(vals.median()) >= thr:
            numer += 1
    passed = (numer / denom) >= frac_req if denom else False
    return {
        "gate": "G5",
        "version": "v2",
        "passed": passed,
        "numerator": numer,
        "denominator": denom,
        "threshold_kwh": thr,
        "aggregation": "median_across_matched_conditions",
        "evidence": "results/stage2/pilot_outcomes.csv",
    }


def gate_g6_v2(outcomes: pd.DataFrame, frontier: pd.DataFrame | None, cfg: dict, sample_ods: list[str]) -> dict[str, Any]:
    """Matched candidate threshold frontier vs T within +10% time, >=1 pp SOC."""
    tt_cap = float(cfg.get("gates", {}).get("G6_time_penalty_fraction", 0.10))
    soc_req = float(cfg.get("gates", {}).get("G6_soc_reduction_pp", 1.0))
    od_frac_req = float(cfg.get("gates", {}).get("G6_od_fraction", 0.10))
    denom = len(sample_ods)
    numer = 0
    details = []

    src = frontier if frontier is not None and not frontier.empty else outcomes
    if src is None or src.empty:
        return {"gate": "G6", "version": "v2", "passed": False, "numerator": 0, "denominator": denom}

    for od in sample_ods:
        od_df = src[src["od_id"] == od] if "od_id" in src.columns else src.iloc[0:0]
        if od_df.empty:
            continue
        # Prefer explicit frontier columns
        hit = False
        if "soc_reduction_pp" in od_df.columns and "within_time_cap" in od_df.columns:
            m = od_df[(od_df["within_time_cap"] == True) & (od_df["soc_reduction_pp"] >= soc_req)]  # noqa: E712
            if not m.empty:
                hit = True
        else:
            # Matched F vs T by scenario+departure
            if "policy" not in od_df.columns:
                continue
            for (sc, dep), g in od_df.groupby(["scenario", "departure_s"]):
                t_rows = g[g["policy"] == "T"]
                f_rows = g[g["policy"] == "F"]
                if t_rows.empty or f_rows.empty:
                    continue
                # Use same k=2
                if "k" in g.columns:
                    t_rows = t_rows[t_rows["k"] == 2]
                    f_rows = f_rows[f_rows["k"] == 2]
                if t_rows.empty or f_rows.empty:
                    continue
                t = t_rows.iloc[0]
                # For each F row at operational selection, compare matched
                for _, f in f_rows.iterrows():
                    tq = float(t.get("Qk_soc_percent", np.nan))
                    fq = float(f.get("Qk_soc_percent", np.nan))
                    tt_t = float(t.get("travel_time_s", np.nan))
                    tt_f = float(f.get("travel_time_s", np.nan))
                    if not np.isfinite(tq) or not np.isfinite(fq) or not np.isfinite(tt_t):
                        continue
                    if (tq - fq) >= soc_req and tt_f <= tt_t * (1 + tt_cap):
                        hit = True
                        break
                if hit:
                    break
        if hit:
            numer += 1
            details.append(od)

    passed = (numer / denom) >= od_frac_req if denom else False
    return {
        "gate": "G6",
        "version": "v2",
        "passed": passed,
        "numerator": numer,
        "denominator": denom,
        "od_fraction_required": od_frac_req,
        "matching": "scenario+departure within OD; frontier preferred",
        "positive_ods_sample": details[:20],
        "evidence": "results/stage2/g6_frontier.csv or pilot_outcomes.csv",
    }


def compute_gates_v2(
    outcomes_path: Path,
    *,
    independent_replay: dict[str, Any] | None = None,
    frontier_path: Path | None = None,
    energy_val: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    out = project_root() / "reports" / "stage2" / "OPPORTUNITY_AUDIT_V2.json"
    if out.is_file() and not force:
        return json.loads(out.read_text(encoding="utf-8"))

    cfg = _load_cfg("stage2")
    # Merge stage1 vehicle/gate thresholds if missing
    cfg1 = _load_cfg("stage1")
    if "gates" not in cfg:
        cfg["gates"] = cfg1.get("gates", {})
    cfg.setdefault("vehicles", cfg1.get("vehicles", {}))

    audit = run_data_audit(force=False)
    outcomes = pd.read_csv(outcomes_path) if outcomes_path.is_file() else pd.DataFrame()
    sites_path = project_root() / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    sites = pd.read_csv(sites_path) if sites_path.is_file() else pd.DataFrame()
    sample_path = project_root() / "results" / "stage1" / "pilot_od_sample.json"
    sample = json.loads(sample_path.read_text(encoding="utf-8")) if sample_path.is_file() else {}
    sample_ods = [
        d["od_id"] for d in sample.get("development", []) if not d.get("holdout")
    ]
    energy_val = energy_val or (
        project_root() / "results" / "stage2" / "energy" / "validation_v2.json"
    )
    if not energy_val.is_file():
        energy_val = project_root() / "results" / "stage1" / "energy" / "validation.json"
    sim_dir = project_root() / "results" / "stage1" / "simulations"
    frontier = pd.read_csv(frontier_path) if frontier_path and frontier_path.is_file() else None

    gates = [
        gate_g1_v2(audit, sim_dir),
        gate_g2_v2(sites, outcomes, cfg, sample_ods),
        gate_g3_v2(outcomes, sample_path, energy_val, independent_replay, cfg),
        gate_g4_v2(outcomes, energy_val, cfg),
        gate_g5_v2(outcomes, cfg, sample_ods),
        gate_g6_v2(outcomes, frontier, cfg, sample_ods),
    ]
    g1g3 = all(g["passed"] for g in gates[:3])
    g4g6_all = all(g["passed"] for g in gates[3:])
    g4g6_any = any(g["passed"] for g in gates[3:])
    if g1g3 and g4g6_all:
        verdict = "GO-ORIGINAL"
    elif g1g3 and gates[3].get("components", [{}])[0].get("passed") and not gates[5]["passed"]:
        # Strong TT signal, G6 fail → candidate for time-accessibility revise
        verdict = "REVISE-TIME-ACCESSIBILITY"
    elif g1g3 and g4g6_any:
        verdict = "REVISE-TIME-ACCESSIBILITY"
    elif g1g3:
        verdict = "NO-GO"
    elif gates[0]["passed"]:
        verdict = "NO-GO"
    else:
        verdict = "BLOCKED"

    # Map to Prompt 02 allowed set
    allowed = {"GO-ORIGINAL", "REVISE-TIME-ACCESSIBILITY", "NO-GO", "BLOCKED"}
    if verdict not in allowed:
        verdict = "NO-GO"

    payload = {
        "verdict": verdict,
        "gates_version": "v2",
        "stage01_verdict_unchanged": "REVISE",
        "gates": gates,
        "development_ods": len(sample_ods),
        "notes": "Corrected semantics; thresholds unchanged from Stage 01.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out, payload)
    atomic_write_json(project_root() / "results" / "stage2" / "gates_v2.json", payload)
    return payload
