"""Stage 5 publication figures from compact CSV evidence."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd

from dart_ev.paths import project_root
from dart_ev.stage5.analyze import ALL_ESTIMATORS, build_route_error_table, primary_outcomes_ready
from dart_ev.util.atomic_io import atomic_write_json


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
    ax.bar(mae.index.astype(str), mae.values, color="#4C72B0")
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
        ax.scatter(e["duration_s"], e["pred_time_s"], s=8, alpha=0.5, color="#55A868")
        lim = max(e["duration_s"].max(), e["pred_time_s"].max())
        ax.plot([0, lim], [0, lim], "k--", lw=0.8)
        ax.set_title(est)
        ax.set_xlabel("Actual in-motion (s)")
        ax.set_ylabel("Predicted (s)")
    fig.suptitle(f"Predicted vs experienced — {phase}")
    fig.tight_layout()
    return _save_fig(fig, f"pred_vs_actual_{phase}", out_dirs)


def _critical_soc_figure(out_dirs: list[Path]) -> list[str]:
    p = project_root() / "results" / "stage5" / "critical_soc.csv"
    if not p.is_file():
        return []
    df = pd.read_csv(p)
    if "SOC_fast" not in df.columns:
        return []
    fig, ax = plt.subplots(figsize=(6, 4))
    vals = pd.to_numeric(df["SOC_fast"], errors="coerce").dropna()
    if len(vals) == 0:
        return []
    ax.hist(vals, bins=30, color="#C44E52", alpha=0.85)
    ax.axvline(0.30, color="black", linestyle="--", label="continuation SOC")
    ax.set_xlabel("SOC_fast threshold")
    ax.set_ylabel("Count")
    ax.set_title("Critical SOC — fastest-path threshold")
    ax.legend()
    return _save_fig(fig, "critical_soc_fast_threshold", out_dirs)


def _placeholder_map(out_dirs: list[Path]) -> list[str]:
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.text(
        0.5,
        0.5,
        "Network / cohort map\n(regenerate when primary geo table frozen)",
        ha="center",
        va="center",
        fontsize=11,
    )
    ax.set_axis_off()
    ax.set_title("Study extent (placeholder)")
    return _save_fig(fig, "fig01_study_map_placeholder", out_dirs)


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

    written.extend(_critical_soc_figure(fig_dirs))
    written.extend(_placeholder_map(fig_dirs))

    status = "ok" if written else "partial"
    manifest = {
        "status": status,
        "primary_outcomes_present": primary_outcomes_ready(),
        "files": written,
        "output_dirs": [str(d.relative_to(root)) for d in fig_dirs],
    }
    atomic_write_json(root / "results" / "stage5" / "figures" / "figure_manifest.json", manifest)
    return manifest