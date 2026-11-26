"""Generate Stage 2 exploratory figures from pilot outcomes (honest data only)."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "stage2" / "plots"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    outcomes = ROOT / "results" / "stage2" / "pilot_outcomes.csv"
    frontier = ROOT / "results" / "stage2" / "g6_frontier.csv"
    if not outcomes.is_file():
        print("missing outcomes")
        return
    df = pd.read_csv(outcomes)
    ste = df[df["policy"].isin(["S", "T", "E"]) & (df["status"] == "ok")].copy()

    # Fig 1: matched travel-time vs energy spread (T policy, k=2)
    t = ste[(ste["policy"] == "T") & (ste["k"] == 2)]
    rows = []
    for od, g in t.groupby("od_id"):
        if g["scenario"].nunique() < 2:
            continue
        tt = g.groupby("scenario")["travel_time_s"].median()
        ee = g.groupby("scenario")["route_energy_kwh"].median()
        rows.append(
            {
                "od_id": od,
                "tt_spread": float(tt.max() - tt.min()),
                "e_spread": float(ee.max() - ee.min()),
                "tt_rel": float((tt.max() - tt.min()) / tt.min()) if tt.min() > 0 else np.nan,
            }
        )
    spread = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(6, 4))
    if not spread.empty:
        ax.scatter(spread["tt_spread"], spread["e_spread"], alpha=0.7, s=20)
        ax.set_xlabel("Between-regime travel-time spread (s)")
        ax.set_ylabel("Between-regime energy spread (kWh)")
        ax.set_title("Matched T routes: traffic vs energy regime spread")
    fig.tight_layout()
    fig.savefig(OUT / "tt_vs_energy_spread.png", dpi=140)
    plt.close(fig)

    # Fig 2: SOC frontier — fraction admissible vs SOC for T vs F
    socs = [5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100]
    fig, ax = plt.subplots(figsize=(6, 4))
    for pol, style in [("T", "-"), ("F", "--")]:
        sub = df[(df["policy"] == pol) & (df["k"] == 2) & (df["status"] == "ok")]
        if pol == "F" and "selection_soc" in sub.columns:
            # Use F rows selected at each SOC
            ys = []
            for s in socs:
                m = sub[np.isclose(sub["selection_soc"].astype(float), s / 100.0)]
                if m.empty:
                    ys.append(np.nan)
                else:
                    col = f"admissible_soc_{s:02d}"
                    ys.append(float(m[col].mean()) if col in m.columns else np.nan)
            ax.plot(socs, ys, style, label=f"{pol} (at-SOC selection)")
        else:
            ys = []
            for s in socs:
                col = f"admissible_soc_{s:02d}"
                ys.append(float(sub[col].mean()) if col in sub.columns and not sub.empty else np.nan)
            ax.plot(socs, ys, style, label=pol)
    ax.set_xlabel("Departure SOC (%)")
    ax.set_ylabel("Fraction admissible (development cases)")
    ax.set_title("SOC admissibility frontier (k=2)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "soc_frontier.png", dpi=140)
    plt.close(fig)

    # Fig 3: G6 frontier SOC reduction histogram
    fig, ax = plt.subplots(figsize=(6, 4))
    if frontier.is_file():
        fr = pd.read_csv(frontier)
        fr = fr[fr["k"] == 2]
        ax.hist(fr["soc_reduction_pp"].clip(-5, 5), bins=30, color="steelblue", edgecolor="white")
        ax.axvline(1.0, color="crimson", linestyle="--", label="G6 threshold 1 pp")
        ax.set_xlabel("SOC reduction vs T within +10% time (pp)")
        ax.set_ylabel("Matched cases")
        ax.set_title("G6 candidate frontier headroom")
        ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "g6_frontier_hist.png", dpi=140)
    plt.close(fig)
    print("wrote plots to", OUT)


if __name__ == "__main__":
    main()
