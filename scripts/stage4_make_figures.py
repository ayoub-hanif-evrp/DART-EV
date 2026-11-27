"""Stage 4 publication figures (PNG + PDF/SVG) from experimental artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "stage4" / "plots"
OUT.mkdir(parents=True, exist_ok=True)
TAB = OUT / "figure_source_tables"
TAB.mkdir(parents=True, exist_ok=True)


def _save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=140)
    fig.savefig(OUT / f"{name}.pdf")
    try:
        fig.savefig(OUT / f"{name}.svg")
    except Exception:
        pass
    plt.close(fig)


def main() -> None:
    cases = ROOT / "results" / "stage4" / "development_cases.csv"
    if not cases.is_file():
        print("missing development_cases.csv")
        return
    df = pd.read_csv(cases)

    # 1) Paired benefits by regime
    rows = []
    for (dest, sc, dep), g in df.groupby(["dest_edge", "scenario", "departure_s"]):
        b1 = g[(g.policy == "B1") & (g.k == 2)]
        b3 = g[(g.policy == "B3") & (g.k == 2)]
        if b1.empty or b3.empty:
            continue
        t1, t3 = float(b1.iloc[0].fixed_pair_worst_s), float(b3.iloc[0].fixed_pair_worst_s)
        if np.isfinite(t1) and np.isfinite(t3):
            rows.append({"scenario": sc, "delta": t1 - t3, "dest_edge": dest, "departure_s": dep})
    rdf = pd.DataFrame(rows)
    rdf.to_csv(TAB / "b3_vs_b1_deltas.csv", index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    order = ["normal", "rush_hour", "night"]
    if not rdf.empty:
        ax.boxplot([rdf.loc[rdf.scenario == s, "delta"].values for s in order], tick_labels=order, showfliers=True)
        ax.axhline(0, color="gray", lw=0.8)
    ax.set_ylabel("B1 − B3 fixed-pair worst (s)")
    ax.set_title("Sequential decision value by regime (simulation)")
    _save(fig, "b3_vs_b1_by_regime")

    # 2) B1/B2/B3 disaggregation
    fig, ax = plt.subplots(figsize=(7, 4))
    for pol_a, pol_b, label in [("B1", "B2", "B2−B1 site rank"), ("B2", "B3", "B3−B2 routing"), ("B1", "B3", "B3−B1 total")]:
        deltas = []
        for (dest, sc, dep), g in df.groupby(["dest_edge", "scenario", "departure_s"]):
            a = g[(g.policy == pol_a) & (g.k == 2)]
            b = g[(g.policy == pol_b) & (g.k == 2)]
            if a.empty or b.empty:
                continue
            ta, tb = float(a.iloc[0].fixed_pair_worst_s), float(b.iloc[0].fixed_pair_worst_s)
            if np.isfinite(ta) and np.isfinite(tb):
                deltas.append(ta - tb)
        if deltas:
            ax.plot(sorted(deltas), np.linspace(0, 1, len(deltas)), label=f"{label} (n={len(deltas)})")
    ax.axvline(0, color="gray", lw=0.8)
    ax.set_xlabel("Paired delta (s)")
    ax.set_ylabel("ECDF")
    ax.set_title("B1/B2/B3 disaggregation (simulation)")
    ax.legend(fontsize=8)
    _save(fig, "b1_b2_b3_ecdf")

    # 3) T1/T2 and T2-T1
    b3 = df[(df.policy == "B3")].copy()
    t1 = b3[b3.k == 1][["dest_edge", "scenario", "departure_s", "T_k_pred_s"]].rename(columns={"T_k_pred_s": "T1"})
    t2 = b3[b3.k == 2][["dest_edge", "scenario", "departure_s", "T_k_pred_s"]].rename(columns={"T_k_pred_s": "T2"})
    tt = t1.merge(t2, on=["dest_edge", "scenario", "departure_s"])
    tt["T2_minus_T1"] = tt["T2"] - tt["T1"]
    tt.to_csv(TAB / "t1_t2.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for sc in order:
        sub = tt[tt.scenario == sc]
        axes[0].scatter(sub.T1, sub.T2, s=12, alpha=0.6, label=sc)
    lim = np.nanmax([tt.T1.max(), tt.T2.max()])
    axes[0].plot([0, lim], [0, lim], "k--", lw=0.7)
    axes[0].set_xlabel("T1 pred (s)")
    axes[0].set_ylabel("T2 pred (s)")
    axes[0].legend(fontsize=7)
    axes[0].set_title("Matched T1 vs T2 (B3)")
    axes[1].hist(tt.T2_minus_T1.replace([np.inf, -np.inf], np.nan).dropna(), bins=30, color="#2c5f7c")
    axes[1].set_xlabel("T2 − T1 (s)")
    axes[1].set_title("Redundancy gap")
    _save(fig, "t1_t2_redundancy")

    # 4) Coverage curves
    deadlines = [5, 10, 15, 20, 30]
    cov_rows = []
    fig, ax = plt.subplots(figsize=(7, 4))
    for pol, ls in [("B1", "--"), ("B2", ":"), ("B3", "-")]:
        sub = df[(df.policy == pol) & (df.k == 2)]
        for kind, col, alpha in [("pred", "T_k_pred_s", 1.0), ("seq_success", "fixed_pair_worst_s", 0.45)]:
            ys = []
            for d in deadlines:
                if kind == "pred":
                    ys.append(float((sub[col] <= d * 60).mean()))
                else:
                    ys.append(float((np.isfinite(sub[col]) & (sub[col] <= d * 60)).mean()))
                cov_rows.append({"policy": pol, "kind": kind, "deadline_min": d, "fraction": ys[-1]})
            ax.plot(deadlines, ys, ls, alpha=alpha, label=f"{pol} {kind}")
    pd.DataFrame(cov_rows).to_csv(TAB / "coverage_curves.csv", index=False)
    ax.set_xlabel("Deadline (min)")
    ax.set_ylabel("Fraction")
    ax.set_title("Coverage vs deadline (simulation)")
    ax.legend(fontsize=7, ncol=2)
    _save(fig, "coverage_curves")

    # 5) Energy saturation
    sens = ROOT / "results" / "stage4" / "sensitivity_summary.json"
    fig, ax = plt.subplots(figsize=(7, 4))
    if sens.is_file():
        doc = json.loads(sens.read_text(encoding="utf-8"))
        sdf = pd.DataFrame(doc.get("soc_saturation") or [])
        if not sdf.empty:
            sdf.to_csv(TAB / "energy_saturation.csv", index=False)
            ax.plot(sdf.soc * 100, sdf.frac_finite_T2, "-o", label="finite T2")
            ax.plot(sdf.soc * 100, sdf.frac_energy_binding_any, "-s", label="any-site energy binding")
            ax.set_xlabel("Continuation SOC (%)")
            ax.set_ylabel("Fraction")
            ax.legend()
            ax.set_title("Energy-budget saturation (sensitivity subset)")
    else:
        ax.text(0.5, 0.5, "sensitivity_summary pending", ha="center", transform=ax.transAxes)
    _save(fig, "energy_budget_saturation")

    # 6) Age sensitivity
    fig, ax = plt.subplots(figsize=(6, 4))
    if sens.is_file():
        doc = json.loads(sens.read_text(encoding="utf-8"))
        adf = pd.DataFrame(doc.get("age_decision_value") or [])
        if not adf.empty:
            adf.to_csv(TAB / "age_decision_value.csv", index=False)
            ax.plot(adf.age_s, adf.median_B1_minus_B3_s, "-o")
            ax.set_xlabel("Max observation age (s)")
            ax.set_ylabel("Median B1−B3 fixed-pair (s)")
            ax.set_title("Age fallback sensitivity")
    _save(fig, "age_sensitivity")

    # 7) Outages
    outage = ROOT / "results" / "stage4" / "sensitivity_outages.csv"
    fig, ax = plt.subplots(figsize=(8, 4))
    if outage.is_file():
        odf = pd.read_csv(outage)
        med = odf.groupby("outage_site")["best_seq_s"].median().replace([np.inf, -np.inf], np.nan).dropna().sort_values()
        med.to_csv(TAB / "outage_median.csv")
        ax.barh([s.split("/")[-1][:28] for s in med.index], med.values, color="#2c5f7c")
        ax.set_xlabel("Median best remaining sequential time (s)")
        ax.set_title("Single-site outage stress (sensitivity subset)")
    _save(fig, "outage_stress")

    # 8) Probe scatter
    pr = ROOT / "results" / "stage4" / "probes" / "development" / "probe_contrasts.csv"
    fig, ax = plt.subplots(figsize=(6, 5))
    if pr.is_file():
        cdf = pd.read_csv(pr)
        cdf.to_csv(TAB / "probe_contrasts.csv", index=False)
        ax.scatter(cdf.B1_worst_s, cdf.B3_worst_s, c="#2c5f7c")
        lim = max(cdf.B1_worst_s.max(), cdf.B3_worst_s.max()) * 1.05
        ax.plot([0, lim], [0, lim], "k--", lw=0.8)
        ax.set_xlabel("SUMO B1 worst (s)")
        ax.set_ylabel("SUMO B3 worst (s)")
        ax.set_title("Matched policy probes (simulation trips)")
    _save(fig, "probe_scatter")

    # 9) Extreme diagnostic
    ex = ROOT / "results" / "stage4" / "probes" / "extreme_diagnostic" / "extreme_probe_contrasts.csv"
    fig, ax = plt.subplots(figsize=(7, 4))
    if ex.is_file():
        edf = pd.read_csv(ex)
        edf.to_csv(TAB / "extreme_probe_contrasts.csv", index=False)
        ax.scatter(edf.stage3_worst_s, edf.sumo_max_alt_s, label="SUMO vs Stage3", c="#c45c26")
        ax.scatter(edf.stage3_worst_s, edf.seq_max_s.replace([np.inf, -np.inf], np.nan), label="Seq vs Stage3", c="#2c5f7c", marker="x")
        ax.set_xlabel("Stage3 worst-loss estimate (s)")
        ax.set_ylabel("Diagnostic time (s)")
        ax.legend(fontsize=8)
        ax.set_title("Extreme diagnostic panel (labeled)")
    else:
        ax.text(0.5, 0.5, "extreme probes pending", ha="center", transform=ax.transAxes)
    _save(fig, "extreme_diagnostic")

    # 10) Inventory + network extent bbox
    sites = pd.read_csv(ROOT / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv")
    fig, ax = plt.subplots(figsize=(7, 6))
    prim_ids = {
        "curated/fastvolt_afriquia_panoramique",
        "curated/fastvolt_marina_shopping",
        "curated/plugshare_massira_corner",
    }
    # Approximate network extent from destinations sample coords if available via edges — use site bbox expanded
    ax.scatter(sites.longitude, sites.latitude, s=12, c="#9aa5b1", alpha=0.35, label="listed sites")
    prim = sites[sites.canonical_id.isin(prim_ids)]
    ax.scatter(prim.longitude, prim.latitude, s=90, c="#c45c26", marker="*", label="primary Type2")
    for _, r in prim.iterrows():
        circ = plt.Circle((r.longitude, r.latitude), r.coord_uncertainty_m / 111_000.0, fill=False, color="#c45c26", lw=0.8)
        ax.add_patch(circ)
        ax.annotate(f"±{int(r.coord_uncertainty_m)}m", (r.longitude, r.latitude), fontsize=7)
    if len(sites):
        pad = 0.02
        ax.set_xlim(sites.longitude.min() - pad, sites.longitude.max() + pad)
        ax.set_ylim(sites.latitude.min() - pad, sites.latitude.max() + pad)
    ax.set_title("Study inventory (partial; network-bounded simulation)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.legend(fontsize=8)
    ax.set_aspect("equal", adjustable="datalim")
    _save(fig, "inventory_map")

    # 11) Speed-integrate comparison
    sp = ROOT / "results" / "stage4" / "sensitivity_speed_integrate.csv"
    fig, ax = plt.subplots(figsize=(6, 4))
    if sp.is_file():
        sdf = pd.read_csv(sp)
        d = sdf["delta_speed_minus_seq_s"].replace([np.inf, -np.inf], np.nan).dropna()
        d.to_csv(TAB / "speed_integrate_delta.csv", index=False)
        ax.hist(d, bins=25, color="#2c5f7c", edgecolor="white")
        ax.axvline(d.median(), color="#c45c26", ls="--", label=f"median={d.median():.1f}s")
        ax.set_xlabel("Speed-integrated − sequential (s)")
        ax.set_title("Alternate retrospective sensitivity")
        ax.legend()
    _save(fig, "speed_integrate_delta")

    print("wrote figures to", OUT)


if __name__ == "__main__":
    main()
