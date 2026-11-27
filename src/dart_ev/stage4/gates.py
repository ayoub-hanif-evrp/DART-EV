"""Stage 4 decision gates V/P/C/M/H computed from artifacts."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def _paired_deltas(df: pd.DataFrame, pol_a: str, pol_b: str, metric: str = "fixed_pair_worst_s") -> pd.DataFrame:
    rows = []
    sub = df[df["policy"].isin([pol_a, pol_b]) & (df["k"] == 2)]
    for (dest, sc, dep), g in sub.groupby(["dest_edge", "scenario", "departure_s"]):
        a = g[g["policy"] == pol_a]
        b = g[g["policy"] == pol_b]
        if a.empty or b.empty:
            continue
        ta = float(a.iloc[0][metric])
        tb = float(b.iloc[0][metric])
        if math.isfinite(ta) and math.isfinite(tb):
            rows.append({"dest_edge": dest, "scenario": sc, "departure_s": dep, "delta": ta - tb, "a": ta, "b": tb})
    return pd.DataFrame(rows)


def _bootstrap_ci(deltas: np.ndarray, seed: int, n: int = 2000) -> dict[str, float]:
    if len(deltas) == 0:
        return {"median": float("nan"), "p2_5": float("nan"), "p97_5": float("nan")}
    rng = np.random.default_rng(seed)
    # Destination-block: unique dests
    # Caller should pass destination-level medians for proper block bootstrap; here simple resample of rows
    boots = []
    for _ in range(n):
        sample = rng.choice(deltas, size=len(deltas), replace=True)
        boots.append(float(np.median(sample)))
    return {
        "median": float(np.median(deltas)),
        "p2_5": float(np.percentile(boots, 2.5)),
        "p97_5": float(np.percentile(boots, 97.5)),
    }


def compute_stage4_gates(
    df: pd.DataFrame,
    cfg: dict,
    *,
    elapsed: float,
    n_dest: int,
    verify: dict,
    cohort: str,
    probe_summary: dict | None = None,
) -> dict[str, Any]:
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    seed = int(cfg.get("bootstrap_seed", 20261127))
    nboot = int(cfg.get("bootstrap_resamples", 2000))

    # Gate V
    gate_V = (
        verify.get("match_fraction", 0) >= 0.95
        and verify.get("n_checked", 0) > 0
        and verify.get("time_match_fraction", 1.0) >= 0.90
    )

    # Gate P: matched T2 regime variation (k-specific T_k_pred)
    b3 = df[(df["policy"] == "B3") & (df["k"] == 2)].copy()
    numer_P = denom_P = 0
    for dest in b3["dest_edge"].unique():
        ok_any = False
        hit = False
        for dep in sorted(b3["departure_s"].unique()):
            sub = b3[(b3["dest_edge"] == dest) & (b3["departure_s"] == dep)]
            piv = sub.groupby("scenario")["T_k_pred_s"].median()
            vals = piv.replace([np.inf, -np.inf], np.nan).dropna()
            if len(vals) >= 2:
                ok_any = True
                base = float(vals.min())
                spread = float(vals.max() - vals.min())
                if base > 0 and spread >= 60 and spread / base >= 0.10:
                    hit = True
        if ok_any:
            denom_P += 1
            if hit:
                numer_P += 1
    coverage_P = denom_P / n_dest if n_dest else 0.0
    gate_P = (numer_P / denom_P >= 0.20 if denom_P else False) and coverage_P >= 0.80

    # Gate C: B3 vs B1 fixed-pair worst sequential
    cdf = _paired_deltas(df, "B1", "B3", "fixed_pair_worst_s")
    median_c = float(cdf["delta"].median()) if not cdf.empty else 0.0
    mean_c = float(cdf["delta"].mean()) if not cdf.empty else 0.0
    dest_gain = cdf.groupby("dest_edge")["delta"].median() >= 60 if not cdf.empty else pd.Series(dtype=float)
    frac_gain = float(dest_gain.mean()) if len(dest_gain) else 0.0
    planned_pairs = n_dest * len(df["scenario"].unique()) * len(df["departure_s"].unique()) if n_dest else 0
    pair_cov = len(cdf) / planned_pairs if planned_pairs else 0.0
    wins = int((cdf["delta"] > 0).sum()) if not cdf.empty else 0
    ties = int((cdf["delta"] == 0).sum()) if not cdf.empty else 0
    losses = int((cdf["delta"] < 0).sum()) if not cdf.empty else 0

    by_regime = {}
    if not cdf.empty:
        for sc, g in cdf.groupby("scenario"):
            by_regime[str(sc)] = {
                "median": float(g["delta"].median()),
                "mean": float(g["delta"].mean()),
                "n": int(len(g)),
                "wins": int((g["delta"] > 0).sum()),
                "losses": int((g["delta"] < 0).sum()),
            }

    # Selected-set deadline success (sequential fixed pair worst <= deadline)
    def _sel_success(policy: str) -> dict[str, float]:
        sub = df[(df["policy"] == policy) & (df["k"] == 2)]
        if sub.empty:
            return {"rate": 0.0, "n": 0, "n_success": 0}
        ok = np.isfinite(sub["fixed_pair_worst_s"]) & (sub["fixed_pair_worst_s"] <= deadline)
        return {"rate": float(ok.mean()), "n": int(len(sub)), "n_success": int(ok.sum())}

    # Predicted coverage vs sequential success confusion (not common oracle)
    def _confusion(policy: str) -> dict[str, float]:
        sub = df[(df["policy"] == policy) & (df["k"] == 2)].copy()
        if sub.empty:
            return {"fp": 0, "fn": 0, "tp": 0, "tn": 0, "n": 0}
        pred = sub["T_k_pred_s"] <= deadline
        real = np.isfinite(sub["fixed_pair_worst_s"]) & (sub["fixed_pair_worst_s"] <= deadline)
        tp = float((pred & real).sum())
        fp = float((pred & ~real).sum())
        fn = float((~pred & real).sum())
        tn = float((~pred & ~real).sum())
        n = float(len(sub))
        return {
            "tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": int(n),
            "fp_rate": fp / n if n else 0.0,
            "fn_rate": fn / n if n else 0.0,
            "fp_incidence": fp / n if n else 0.0,
        }

    conf_b1 = _confusion("B1")
    conf_b3 = _confusion("B3")
    fp_reduction_pp = (conf_b1.get("fp_rate", 0) - conf_b3.get("fp_rate", 0)) * 100
    fn_increase_pp = (conf_b3.get("fn_rate", 0) - conf_b1.get("fn_rate", 0)) * 100
    suc_b1 = _sel_success("B1")
    suc_b3 = _sel_success("B3")
    success_pp = (suc_b3["rate"] - suc_b1["rate"]) * 100

    gate_C = (
        (median_c >= 60 and frac_gain >= 0.10 and pair_cov >= 0.80)
        or (fp_reduction_pp >= 5.0 and fn_increase_pp <= 5.0 and pair_cov >= 0.80)
        or (success_pp >= 5.0 and fn_increase_pp <= 5.0 and pair_cov >= 0.80)
    )

    # B3 vs B2, B2 vs B1
    b3b2 = _paired_deltas(df, "B2", "B3", "fixed_pair_worst_s")
    b2b1 = _paired_deltas(df, "B1", "B2", "fixed_pair_worst_s")

    boot = _bootstrap_ci(cdf["delta"].to_numpy() if not cdf.empty else np.array([]), seed, nboot)

    # Dest-block bootstrap
    dest_med = cdf.groupby("dest_edge")["delta"].median().to_numpy() if not cdf.empty else np.array([])
    boot_dest = _bootstrap_ci(dest_med, seed + 1, nboot)

    # Gate M from probe summary if provided
    gate_M = None
    m_detail = probe_summary or {}
    if probe_summary:
        comp = float(probe_summary.get("completion_fraction", 0))
        med = float(probe_summary.get("median_B1_minus_B3_worst_s", float("nan")))
        succ_pp = float(probe_summary.get("deadline_success_pp_B3_minus_B1", 0))
        gate_M = comp >= 0.80 and (
            (math.isfinite(med) and med > 0)
            or (succ_pp >= 5.0 and (not math.isfinite(med) or med >= 0))
        )

    # Energy binding
    bind_col = df.get("energy_unconstrained_feasible_all_b3")
    energy_binding_frac = None
    if bind_col is not None:
        s = df[(df["policy"] == "B3") & (df["k"] == 2)]["energy_unconstrained_feasible_all_b3"].dropna()
        if len(s):
            energy_binding_frac = float(1.0 - s.astype(bool).mean())

    if not gate_V:
        verdict = "BLOCKED"
    elif gate_P and gate_C and (gate_M is True):
        verdict = "GO-ANALYSIS-VALIDATED"  # provisional until holdout H
    elif gate_P and gate_C and gate_M is None:
        verdict = "DEVELOPMENT_PASS_PENDING_M_H"
    elif gate_P and not gate_C:
        verdict = "DESCRIPTIVE-ONLY"
    elif gate_V and gate_P:
        verdict = "DESCRIPTIVE-ONLY"
    else:
        verdict = "NO-GO"

    return {
        "status": "ok",
        "cohort": cohort,
        "elapsed_s": elapsed,
        "n_destinations": n_dest,
        "n_case_rows": int(len(df)),
        "gate_V": {"passed": gate_V, **verify},
        "gate_P": {
            "passed": gate_P,
            "numerator": numer_P,
            "denominator": denom_P,
            "coverage": coverage_P,
        },
        "gate_C": {
            "passed": gate_C,
            "median_B1_minus_B3_fixed_pair_s": median_c,
            "mean_B1_minus_B3_fixed_pair_s": mean_c,
            "dest_fraction_ge_60s": frac_gain,
            "pair_coverage": pair_cov,
            "wins_ties_losses": [wins, ties, losses],
            "by_regime": by_regime,
            "fp_reduction_pp_B1_to_B3": fp_reduction_pp,
            "fn_increase_pp": fn_increase_pp,
            "selected_success_pp_B3_minus_B1": success_pp,
            "confusion_B1": conf_b1,
            "confusion_B3": conf_b3,
            "success_B1": suc_b1,
            "success_B3": suc_b3,
            "n_paired": int(len(cdf)),
            "bootstrap_row_median_ci": boot,
            "bootstrap_dest_median_ci": boot_dest,
            "B3_vs_B2_median": float(b3b2["delta"].median()) if not b3b2.empty else None,
            "B2_vs_B1_median": float(b2b1["delta"].median()) if not b2b1.empty else None,
        },
        "gate_M": {"passed": gate_M, **m_detail} if probe_summary is not None else {"passed": None, "note": "probes_pending"},
        "energy_binding_fraction_b3_sites": energy_binding_frac,
        "verdict_development": verdict,
        "stage3_historical_median_78s": 78.1018,
        "old_G4_G6": "FAIL_unchanged",
        "dart_gate_D": "FAIL_unchanged_negative_comparator",
    }
