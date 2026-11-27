"""Stage 4 figures from corrected experimental artifacts."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "stage4" / "plots"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    cases = ROOT / "results" / "stage4" / "development_cases.csv"
    if not cases.is_file():
        print("missing development_cases.csv")
        return
    df = pd.read_csv(cases)
    # Paired B1-B3 by regime
    rows = []
    for (dest, sc, dep), g in df.groupby(["dest_edge", "scenario", "departure_s"]):
        b1 = g[(g.policy == "B1") & (g.k == 2)]
        b3 = g[(g.policy == "B3") & (g.k == 2)]
        if b1.empty or b3.empty:
            continue
        t1, t3 = float(b1.iloc[0].fixed_pair_worst_s), float(b3.iloc[0].fixed_pair_worst_s)
        if np.isfinite(t1) and np.isfinite(t3):
            rows.append({"scenario": sc, "delta": t1 - t3})
    rdf = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(7, 4))
    if not rdf.empty:
        order = ["normal", "rush_hour", "night"]
        data = [rdf.loc[rdf.scenario == s, "delta"].values for s in order]
        ax.boxplot(data, tick_labels=order, showfliers=False)
        ax.axhline(0, color="gray", lw=0.8)
        ax.set_ylabel("B1 − B3 fixed-pair worst (s)")
        ax.set_title("Sequential decision value by regime (simulation)")
    fig.tight_layout()
    fig.savefig(OUT / "b3_vs_b1_by_regime.png", dpi=140)
    fig.savefig(OUT / "b3_vs_b1_by_regime.pdf")
    plt.close(fig)

    # Coverage curves
    deadlines = [5, 10, 15, 20, 30]
    fig, ax = plt.subplots(figsize=(7, 4))
    for pol, ls in [("B1", "--"), ("B3", "-"), ("B2", ":")]:
        sub = df[(df.policy == pol) & (df.k == 2)]
        ys = [float((sub.T_k_pred_s <= d * 60).mean()) for d in deadlines]
        ax.plot(deadlines, ys, ls, label=f"{pol} pred")
        ys2 = [float((np.isfinite(sub.fixed_pair_worst_s) & (sub.fixed_pair_worst_s <= d * 60)).mean()) for d in deadlines]
        ax.plot(deadlines, ys2, ls, alpha=0.5, label=f"{pol} seq success")
    ax.set_xlabel("Deadline (min)")
    ax.set_ylabel("Fraction")
    ax.set_title("Predicted coverage vs sequential selected-set success")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "coverage_curves.png", dpi=140)
    fig.savefig(OUT / "coverage_curves.pdf")
    plt.close(fig)

    # Probe scatter if available
    pr = ROOT / "results" / "stage4" / "probes" / "development" / "probe_contrasts.csv"
    fig, ax = plt.subplots(figsize=(6, 5))
    if pr.is_file():
        cdf = pd.read_csv(pr)
        ax.scatter(cdf.B1_worst_s, cdf.B3_worst_s, c="#2c5f7c")
        lim = max(cdf.B1_worst_s.max(), cdf.B3_worst_s.max()) * 1.05
        ax.plot([0, lim], [0, lim], "k--", lw=0.8)
        ax.set_xlabel("SUMO B1 worst fixed-pair (s)")
        ax.set_ylabel("SUMO B3 worst fixed-pair (s)")
        ax.set_title("Matched policy probes")
    else:
        ax.text(0.5, 0.5, "probes pending", ha="center", transform=ax.transAxes)
    fig.tight_layout()
    fig.savefig(OUT / "probe_scatter.png", dpi=140)
    fig.savefig(OUT / "probe_scatter.pdf")
    plt.close(fig)

    # Inventory map reuse
    sites = pd.read_csv(ROOT / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv")
    fig, ax = plt.subplots(figsize=(7, 6))
    prim_ids = {
        "curated/fastvolt_afriquia_panoramique",
        "curated/fastvolt_marina_shopping",
        "curated/plugshare_massira_corner",
    }
    prim = sites[sites.canonical_id.isin(prim_ids)]
    ax.scatter(sites.longitude, sites.latitude, s=15, c="#9aa5b1", alpha=0.4, label="listed")
    ax.scatter(prim.longitude, prim.latitude, s=80, c="#c45c26", marker="*", label="primary Type2")
    for _, r in prim.iterrows():
        ax.annotate(f"±{r.coord_uncertainty_m}m", (r.longitude, r.latitude), fontsize=7)
    ax.set_title("Partial inventory (network-bounded; simulation study)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "inventory_map.png", dpi=140)
    fig.savefig(OUT / "inventory_map.pdf")
    plt.close(fig)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
