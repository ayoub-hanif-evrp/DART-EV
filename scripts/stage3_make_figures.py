"""Generate Stage 3 figures from experimental artifacts (no invented results)."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "stage3" / "plots"
OUT.mkdir(parents=True, exist_ok=True)


def _load_cases() -> pd.DataFrame:
    return pd.read_csv(ROOT / "results" / "stage3" / "primary_cases.csv")


def fig_t2_by_regime(df: pd.DataFrame) -> None:
    b3 = df[(df["policy"] == "B3") & (df["k"] == 2)].copy()
    b3["T_k_pred_s"] = b3["T_k_pred_s"].replace([np.inf, -np.inf], np.nan)
    fig, ax = plt.subplots(figsize=(7, 4))
    order = ["normal", "rush_hour", "night"]
    data = [b3.loc[b3["scenario"] == s, "T_k_pred_s"].dropna().values for s in order]
    ax.boxplot(data, tick_labels=order, showfliers=False)
    ax.set_ylabel("Predicted T2 (s)")
    ax.set_title("Paired-cohort T2 by regime (B3, k=2)")
    fig.tight_layout()
    fig.savefig(OUT / "t2_by_regime.png", dpi=140)
    plt.close(fig)


def fig_coverage_vs_deadline(df: pd.DataFrame) -> None:
    deadlines = [5, 10, 15, 20, 30]
    fig, ax = plt.subplots(figsize=(7, 4))
    for pol, style in [("B1", "--"), ("B3", "-"), ("DART", ":")]:
        sub = df[(df["policy"] == pol) & (df["k"] == 2)].copy()
        ys = []
        for d in deadlines:
            thr = d * 60.0
            ys.append(float((sub["T_k_pred_s"] <= thr).mean()) if len(sub) else np.nan)
        ax.plot(deadlines, ys, style, label=pol)
    ax.axvline(15, color="gray", lw=0.8, alpha=0.7)
    ax.set_xlabel("Deadline (min)")
    ax.set_ylabel("Predicted coverage fraction")
    ax.set_title("Coverage vs deadline (k=2)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "coverage_vs_deadline.png", dpi=140)
    plt.close(fig)


def fig_b3_vs_b1(df: pd.DataFrame) -> None:
    rows = []
    for (dest, sc, dep), g in df.groupby(["dest_edge", "scenario", "departure_s"]):
        b1 = g[(g["policy"] == "B1") & (g["k"] == 2)]
        b3 = g[(g["policy"] == "B3") & (g["k"] == 2)]
        if b1.empty or b3.empty:
            continue
        t1 = float(b1.iloc[0]["worst_single_site_loss_s"])
        t3 = float(b3.iloc[0]["worst_single_site_loss_s"])
        if np.isfinite(t1) and np.isfinite(t3):
            rows.append(t1 - t3)
    fig, ax = plt.subplots(figsize=(7, 4))
    if rows:
        ax.hist(rows, bins=30, color="#2c5f7c", edgecolor="white")
        ax.axvline(np.median(rows), color="#c45c26", ls="--", label=f"median={np.median(rows):.1f}s")
    ax.set_xlabel("B1 − B3 worst-single-site-loss (s)")
    ax.set_ylabel("Cases")
    ax.set_title("Realized decision value (failures excluded if non-finite)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "b3_vs_b1_deltas.png", dpi=140)
    plt.close(fig)


def fig_energy_budget_saturation(df: pd.DataFrame) -> None:
    sens = ROOT / "results" / "stage3" / "sensitivity_summary.json"
    fig, ax = plt.subplots(figsize=(7, 4))
    if sens.is_file():
        import json

        doc = json.loads(sens.read_text(encoding="utf-8"))
        rows = doc.get("soc_saturation") or []
        if rows:
            sdf = pd.DataFrame(rows).sort_values("soc")
            ax.plot(sdf["soc"] * 100, sdf["frac_finite_T2"], "-o", label="finite T2")
            ax.plot(sdf["soc"] * 100, sdf["frac_energy_binding"], "-s", label="near budget binding")
            ax.set_xlabel("Continuation SOC (%)")
            ax.set_ylabel("Fraction of sensitivity cases")
            ax.set_title("Energy-budget saturation (controlled subset)")
            ax.legend()
        else:
            ax.text(0.5, 0.5, "No SOC saturation rows", ha="center")
    else:
        # Fallback from primary frontiers
        fr = pd.read_csv(ROOT / "results" / "stage3" / "site_frontiers.csv")
        budget = float(df["budget_kwh"].dropna().iloc[0])
        fr = fr[fr["status"] == "ok"]
        ax.hist(fr["pred_energy_kwh"], bins=30, color="#2c5f7c", edgecolor="white")
        ax.axvline(budget, color="#c45c26", ls="--", label=f"budget={budget:.2f} kWh")
        ax.set_xlabel("Predicted path energy (kWh)")
        ax.set_ylabel("Site-path rows")
        ax.set_title("Energy vs continuation budget (primary SOC 30%)")
        ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "energy_budget_saturation.png", dpi=140)
    plt.close(fig)


def fig_single_site_loss(df: pd.DataFrame) -> None:
    outage = df[df["policy"] == "B3_outage"].copy()
    fig, ax = plt.subplots(figsize=(8, 4))
    if not outage.empty:
        med = outage.groupby("outage_site")["realized_time_s"].median().sort_values()
        med = med.replace([np.inf, -np.inf], np.nan).dropna()
        labels = [s.split("/")[-1][:28] for s in med.index]
        ax.barh(labels, med.values, color="#2c5f7c")
        ax.set_xlabel("Median realized time under one-site outage (s)")
        ax.set_title("Single-site removal stress (B3 remaining best)")
    fig.tight_layout()
    fig.savefig(OUT / "single_site_loss.png", dpi=140)
    plt.close(fig)
    # Table
    if not outage.empty:
        tbl = (
            outage.groupby("outage_site")["realized_time_s"]
            .agg(["count", "median", "mean"])
            .reset_index()
        )
        tbl.to_csv(OUT / "single_site_loss_table.csv", index=False)


def fig_inventory_map() -> None:
    sites = pd.read_csv(ROOT / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv")
    fig, ax = plt.subplots(figsize=(7, 6))
    # Network extent from destination sample if coords unavailable — plot site lon/lat
    lon_col, lat_col = "longitude", "latitude"
    if lon_col in sites.columns and lat_col in sites.columns:
        primary_ids = {
            "curated/fastvolt_afriquia_panoramique",
            "curated/fastvolt_marina_shopping",
            "curated/plugshare_massira_corner",
        }
        prim = sites[sites["canonical_id"].isin(primary_ids)] if "canonical_id" in sites.columns else sites.head(0)
        oth = sites[~sites["canonical_id"].isin(primary_ids)] if "canonical_id" in sites.columns else sites
        if not oth.empty:
            ax.scatter(oth[lon_col], oth[lat_col], s=20, c="#9aa5b1", alpha=0.5, label="other listed")
        if not prim.empty:
            ax.scatter(prim[lon_col], prim[lat_col], s=80, c="#c45c26", marker="*", label="Stage3 Type2 cohort")
            for _, r in prim.iterrows():
                unc = r.get("coord_uncertainty_m", "")
                ax.annotate(
                    f"{str(r['canonical_id']).split('/')[-1][:18]}\n±{unc}m",
                    (r[lon_col], r[lat_col]),
                    fontsize=7,
                    xytext=(4, 4),
                    textcoords="offset points",
                )
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
        ax.set_title("Study inventory (partial; network-bounded)")
        ax.legend(loc="best", fontsize=8)
        ax.set_aspect("equal", adjustable="datalim")
    else:
        ax.text(0.5, 0.5, "Site coordinates columns missing", ha="center", transform=ax.transAxes)
    fig.tight_layout()
    fig.savefig(OUT / "inventory_map.png", dpi=140)
    plt.close(fig)


def fig_paired_probes() -> None:
    path = ROOT / "results" / "stage3" / "paired_probes" / "paired_contrasts.csv"
    fig, ax = plt.subplots(figsize=(7, 4))
    if path.is_file():
        cdf = pd.read_csv(path)
        ax.scatter(cdf["duration_spread_s"], cdf["energy_spread_kwh"], s=40, c="#2c5f7c")
        ax.axhline(0.2, color="#c45c26", ls="--", label="G4 energy thresh 0.2 kWh")
        ax.set_xlabel("Between-regime duration spread (s)")
        ax.set_ylabel("Between-regime energy spread (kWh)")
        ax.set_title("Paired cross-regime probes (fixed geometries)")
        ax.legend()
    else:
        ax.text(0.5, 0.5, "paired_contrasts.csv missing", ha="center", transform=ax.transAxes)
    fig.tight_layout()
    fig.savefig(OUT / "paired_probe_energy.png", dpi=140)
    plt.close(fig)


def main() -> None:
    df = _load_cases()
    fig_t2_by_regime(df)
    fig_coverage_vs_deadline(df)
    fig_b3_vs_b1(df)
    fig_energy_budget_saturation(df)
    fig_single_site_loss(df)
    fig_inventory_map()
    fig_paired_probes()
    print("wrote figures to", OUT)


if __name__ == "__main__":
    main()
