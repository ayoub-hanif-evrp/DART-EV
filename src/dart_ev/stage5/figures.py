"""Stage 5 publication figures from compact CSV evidence."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np
import pandas as pd

from dart_ev.paths import project_root
from dart_ev.stage5.analyze import ALL_ESTIMATORS, build_route_error_table, primary_outcomes_ready
from dart_ev.util.atomic_io import atomic_write_json

# Colorblind-aware qualitative palette
_COLORS = {
    "F0": "#7F7F7F",
    "F1": "#4C72B0",
    "F2": "#8172B3",
    "F3": "#CCB974",
    "F4": "#55A868",
    "F5": "#C44E52",
    "F6": "#64B5CD",
    "B1": "#4C72B0",
    "B2": "#55A868",
    "B3": "#C44E52",
    "BH": "#8172B3",
    "BR": "#CCB974",
}


def _save_fig(fig: plt.Figure, stem: str, out_dirs: list[Path]) -> list[str]:
    written: list[str] = []
    for d in out_dirs:
        d.mkdir(parents=True, exist_ok=True)
        for ext in ("png", "pdf"):
            p = d / f"{stem}.{ext}"
            fig.savefig(p, dpi=300 if ext == "png" else None, bbox_inches="tight")
            written.append(str(p.relative_to(project_root())))
    plt.close(fig)
    return written


def _estimator_error_figure(err: pd.DataFrame, phase: str, out_dirs: list[Path]) -> list[str]:
    if err.empty:
        return []
    causal = [e for e in ALL_ESTIMATORS if e in err["estimator"].unique()]
    mae = err.groupby("estimator")["abs_error_s"].median().reindex(causal).dropna()
    fig, ax = plt.subplots(figsize=(6, 4))
    colors = [_COLORS.get(str(e), "#4C72B0") for e in mae.index]
    ax.bar(mae.index.astype(str), mae.values, color=colors)
    ax.set_ylabel("Median absolute error (s)")
    ax.set_xlabel("Estimator")
    ax.set_title(f"Route time error — {phase}")
    return _save_fig(fig, f"estimator_median_ae_{phase}", out_dirs)


def _scatter_pred_actual(err: pd.DataFrame, phase: str, out_dirs: list[Path]) -> list[str]:
    sub = err[err["estimator"].isin(["F1", "F4", "F5", "F6"])]
    if sub.empty:
        return []
    fig, axes = plt.subplots(2, 2, figsize=(8, 8), sharex=True, sharey=True)
    for ax, est in zip(axes.ravel(), ["F1", "F4", "F5", "F6"]):
        e = sub[sub["estimator"] == est]
        if e.empty:
            ax.set_visible(False)
            continue
        ax.scatter(e["duration_s"], e["pred_time_s"], s=8, alpha=0.45, color=_COLORS.get(est, "#55A868"))
        lim = max(float(e["duration_s"].max()), float(e["pred_time_s"].max()), 1.0)
        ax.plot([0, lim], [0, lim], "k--", lw=0.8)
        ax.set_title(est)
        ax.set_xlabel("Actual in-motion (s)")
        ax.set_ylabel("Predicted (s)")
    fig.suptitle(f"Predicted vs experienced — {phase}")
    fig.tight_layout()
    return _save_fig(fig, f"pred_vs_actual_{phase}", out_dirs)


def _mechanism_error_figure(err: pd.DataFrame, phase: str, out_dirs: list[Path]) -> list[str]:
    """Fig 3: absolute/signed error vs support proxy, congestion, F6 vs F1/F5."""
    need = {"estimator", "abs_error_s", "signed_error_s", "duration_s", "imputed_fraction"}
    if err.empty or not need.issubset(err.columns):
        return []
    causal = err[err["estimator"].isin(["F1", "F5", "F6"])].copy()
    if causal.empty:
        return []
    root = project_root()
    src = causal[
        [
            "estimator",
            "seed",
            "scenario",
            "dest_edge",
            "duration_s",
            "imputed_fraction",
            "signed_error_s",
            "abs_error_s",
        ]
    ]
    src.to_csv(root / "results" / "stage5" / "figures" / f"source_mechanism_{phase}.csv", index=False)

    fig, axes = plt.subplots(2, 2, figsize=(9, 8))
    ax = axes[0, 0]
    for est, g in causal.groupby("estimator"):
        ax.scatter(
            g["imputed_fraction"],
            g["abs_error_s"],
            s=10,
            alpha=0.4,
            label=str(est),
            color=_COLORS.get(str(est), None),
        )
    ax.set_xlabel("Imputed fraction (fallback / low support proxy)")
    ax.set_ylabel("|error| (s)")
    ax.set_title("Absolute error vs sample support proxy")
    ax.legend(fontsize=8)

    ax = axes[0, 1]
    for est, g in causal.groupby("estimator"):
        ax.scatter(
            g["duration_s"],
            g["signed_error_s"],
            s=10,
            alpha=0.4,
            label=str(est),
            color=_COLORS.get(str(est), None),
        )
    ax.axhline(0, color="k", lw=0.7)
    ax.set_xlabel("Experienced duration (s)")
    ax.set_ylabel("Signed error pred−actual (s)")
    ax.set_title("Signed error vs congestion (duration)")
    ax.legend(fontsize=8)

    ax = axes[1, 0]
    # Tail: top-decile experienced duration
    thr = causal["duration_s"].quantile(0.9)
    tail = causal[causal["duration_s"] >= thr]
    if not tail.empty:
        med = tail.groupby("estimator")["abs_error_s"].median().reindex(["F1", "F5", "F6"]).dropna()
        ax.bar(med.index.astype(str), med.values, color=[_COLORS.get(str(e), "#4C72B0") for e in med.index])
    ax.set_ylabel("Median |error| (s)")
    ax.set_title(f"Congestion tail (duration ≥ {thr:.0f} s)")

    ax = axes[1, 1]
    wide = causal.pivot_table(
        index=["seed", "scenario", "dest_edge", "duration_s"],
        columns="estimator",
        values="abs_error_s",
        aggfunc="first",
    ).reset_index()
    if {"F1", "F5", "F6"}.issubset(wide.columns):
        ax.scatter(wide["F1"], wide["F6"], s=12, alpha=0.45, color=_COLORS["F6"], label="F6 vs F1")
        ax.scatter(wide["F5"], wide["F6"], s=12, alpha=0.45, color=_COLORS["F5"], label="F6 vs F5")
        lim = float(np.nanmax([wide["F1"].max(), wide["F5"].max(), wide["F6"].max(), 1.0]))
        ax.plot([0, lim], [0, lim], "k--", lw=0.8)
        ax.set_xlabel("Comparator |error| (s)")
        ax.set_ylabel("F6 |error| (s)")
        ax.set_title("F6 versus F1 / F5")
        ax.legend(fontsize=8)
    else:
        ax.set_visible(False)

    fig.suptitle(f"Mechanism — estimation error drivers ({phase})")
    fig.tight_layout()
    return _save_fig(fig, f"fig03_mechanism_{phase}", out_dirs)


def _deadline_accessibility_figure(out_dirs: list[Path]) -> list[str]:
    """Fig 4: experienced k=2 deadline accessibility curves by policy."""
    root = project_root()
    path = root / "results" / "stage5" / "primary_test" / "role_outcomes.csv"
    if not path.is_file():
        return []
    roles = pd.read_csv(path)
    if roles.empty or "request_to_arrival_s" not in roles.columns:
        return []
    k2 = roles[(roles.get("k", 0) == 2) & (roles["completed"] == True)].copy()  # noqa: E712
    if k2.empty:
        return []
    # Pair max request-to-arrival per case×policy (k=2 accessibility)
    rows = []
    for (cid, pol, seed), g in k2.groupby(["case_id", "policy", "seed"]):
        vals = pd.to_numeric(g["request_to_arrival_s"], errors="coerce")
        if vals.notna().sum() < 2:
            continue
        rows.append(
            {
                "case_id": cid,
                "policy": pol,
                "seed": seed,
                "scenario": g.iloc[0]["scenario"],
                "T2_request_arrival_s": float(vals.max()),
            }
        )
    pairs = pd.DataFrame(rows)
    if pairs.empty:
        return []
    pairs.to_csv(root / "results" / "stage5" / "figures" / "source_deadline_accessibility.csv", index=False)

    deadlines = [5, 10, 15, 20, 30]
    policies = [p for p in ("B1", "B2", "B3", "BH", "BR") if p in pairs["policy"].unique()]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for pol in policies:
        sub = pairs[pairs["policy"] == pol]
        n = len(sub)
        if n == 0:
            continue
        rates = [(pd.to_numeric(sub["T2_request_arrival_s"], errors="coerce") <= d * 60).mean() for d in deadlines]
        ax.plot(
            deadlines,
            rates,
            marker="o",
            label=f"{pol} (n={n})",
            color=_COLORS.get(pol, None),
        )
    # Missingness note: BR is subset
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Deadline (min)")
    ax.set_ylabel("Fraction of cases with T2 request-to-arrival ≤ deadline")
    ax.set_title("Experienced k=2 deadline accessibility (primary_test)")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(True, alpha=0.3)
    return _save_fig(fig, "fig04_deadline_accessibility", out_dirs)


def _critical_soc_figure(out_dirs: list[Path]) -> list[str]:
    p = project_root() / "results" / "stage5" / "critical_soc.csv"
    if not p.is_file():
        return []
    df = pd.read_csv(p)
    col = "soc_fast" if "soc_fast" in df.columns else ("SOC_fast" if "SOC_fast" in df.columns else None)
    if col is None:
        return []
    fig, ax = plt.subplots(figsize=(6, 4))
    vals = pd.to_numeric(df[col], errors="coerce").dropna()
    if len(vals) == 0:
        return []
    ax.hist(vals, bins=30, color="#C44E52", alpha=0.85, cumulative=True, density=True, histtype="step")
    ax.axvline(0.30, color="black", linestyle="--", label="continuation SOC=0.30")
    ax.set_xlabel("SOC_fast threshold")
    ax.set_ylabel("CDF")
    ax.set_title("Critical SOC — fastest-path threshold CDF")
    ax.legend()
    return _save_fig(fig, "critical_soc_fast_threshold", out_dirs)


def _snap_sensitivity_figure(out_dirs: list[Path]) -> list[str]:
    p = project_root() / "results" / "stage5" / "snap_sensitivity_cases.csv"
    if not p.is_file():
        return []
    df = pd.read_csv(p)
    alt = df[df["snap_variant"] != "baseline"]
    if alt.empty or "delta_T2_s" not in alt.columns:
        return []
    fig, ax = plt.subplots(figsize=(6, 4))
    for est, g in alt.groupby("estimator"):
        vals = pd.to_numeric(g["delta_T2_s"], errors="coerce").dropna().abs()
        if vals.empty:
            continue
        ax.hist(vals, bins=25, alpha=0.45, label=str(est), color=_COLORS.get(str(est), None))
    ax.set_xlabel("|Δ T2| (s) vs baseline snap")
    ax.set_ylabel("Count")
    ax.set_title("Modeled alternative-snap sensitivity")
    ax.legend(fontsize=8)
    return _save_fig(fig, "snap_sensitivity_delta_T2", out_dirs)


def _study_map_figure(out_dirs: list[Path]) -> list[str]:
    """Fig 1: schematic cohort / site map from frozen case tables (no fake geo heatmap)."""
    root = project_root()
    rows = []
    for phase, label in (
        ("planned_cases_calibration.csv", "calibration"),
        ("planned_cases_primary.csv", "primary"),
        ("planned_cases_spatial.csv", "spatial"),
    ):
        p = root / "results" / "stage5" / phase
        if not p.is_file():
            continue
        df = pd.read_csv(p)
        for dest in sorted(df["dest_edge"].astype(str).unique()):
            rows.append({"cohort": label, "dest_edge": dest})
    sites = root / "results" / "stage5" / "site_snap_candidates.csv"
    site_rows = pd.read_csv(sites) if sites.is_file() else pd.DataFrame()

    fig, ax = plt.subplots(figsize=(7.5, 5))
    cohort_df = pd.DataFrame(rows)
    ymap = {"calibration": 2, "primary": 1, "spatial": 0}
    colors = {"calibration": "#4C72B0", "primary": "#C44E52", "spatial": "#55A868"}
    if not cohort_df.empty:
        for cohort, g in cohort_df.groupby("cohort"):
            xs = np.arange(len(g))
            ax.scatter(
                xs,
                np.full(len(g), ymap.get(str(cohort), 0)),
                s=36,
                alpha=0.85,
                color=colors.get(str(cohort), "#7F7F7F"),
                label=f"{cohort} dests (n={len(g)})",
            )
            for i, dest in enumerate(g["dest_edge"].tolist()):
                if i % max(1, len(g) // 6) == 0:
                    ax.text(i, ymap.get(str(cohort), 0) + 0.12, str(dest)[-6:], fontsize=6, ha="center", rotation=45)
    if not site_rows.empty:
        for i, r in site_rows.iterrows():
            ax.axhline(-0.6 - 0.15 * i, color="#8172B3", lw=1.2, alpha=0.7)
            unc = r.get("coord_uncertainty_m", "?")
            ax.text(
                0.02,
                -0.6 - 0.15 * i,
                f"site {r['site_id'].split('/')[-1]}  unc±{unc}m  alts={r.get('n_alternative_snaps_selected', 0)}",
                transform=ax.get_yaxis_transform(),
                fontsize=7,
                va="center",
                color="#333333",
            )
    ax.set_yticks([2, 1, 0])
    ax.set_yticklabels(["calibration", "primary", "spatial"])
    ax.set_xlabel("Destination index within cohort (edge IDs annotated)")
    ax.set_title("Study cohorts and Type2 site snap uncertainty (schematic)")
    ax.legend(loc="upper right", fontsize=8)
    ax.set_ylim(-1.2, 2.8)
    note = "Schematic from frozen case tables — not a geographic boundary heatmap."
    ax.text(0.5, -0.08, note, transform=ax.transAxes, ha="center", fontsize=7, style="italic")
    return _save_fig(fig, "fig01_study_map", out_dirs)


def generate_stage5_figures(*, force: bool = False) -> dict:
    root = project_root()
    fig_dirs = [root / "results" / "stage5" / "figures", root / "paper" / "figures"]
    for d in fig_dirs:
        d.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    phases = ["calibration"]
    if primary_outcomes_ready():
        phases.append("primary_test")

    for phase in phases:
        base = root / "results" / "stage5" / phase
        pred = base / "predictions" / "estimator_predictions.csv"
        probes = base / "probe_results.csv"
        roles = base / "role_outcomes.csv"
        outcomes_path = probes if probes.is_file() else roles
        if not pred.is_file() or not outcomes_path.is_file():
            continue
        err = build_route_error_table(phase, predictions=pd.read_csv(pred), outcomes=pd.read_csv(outcomes_path))
        err.to_csv(root / "results" / "stage5" / "figures" / f"source_route_errors_{phase}.csv", index=False)
        written.extend(_estimator_error_figure(err, phase, fig_dirs))
        written.extend(_scatter_pred_actual(err, phase, fig_dirs))
        if phase == "primary_test":
            written.extend(_mechanism_error_figure(err, phase, fig_dirs))

    written.extend(_deadline_accessibility_figure(fig_dirs))
    written.extend(_critical_soc_figure(fig_dirs))
    written.extend(_snap_sensitivity_figure(fig_dirs))
    written.extend(_study_map_figure(fig_dirs))

    status = "ok" if written else "partial"
    manifest = {
        "status": status,
        "primary_outcomes_present": primary_outcomes_ready(),
        "files": written,
        "output_dirs": [str(d.relative_to(root)) for d in fig_dirs],
        "main_figures": [
            "fig01_study_map",
            "pred_vs_actual_primary_test",
            "fig03_mechanism_primary_test",
            "fig04_deadline_accessibility",
        ],
        "supplementary": [
            "critical_soc_fast_threshold",
            "snap_sensitivity_delta_T2",
            "estimator_median_ae_*",
        ],
    }
    atomic_write_json(root / "results" / "stage5" / "figures" / "figure_manifest.json", manifest)
    return manifest
