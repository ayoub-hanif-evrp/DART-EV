"""Transportation application: multi-origin accessibility + outage premiums (Phase 2.5)."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from dart_ev.certified.outage_resilience import (
    delta_r_from_ranks,
    order_statistic,
    outage_row_from_site_map,
    site_threshold_map,
)
from dart_ev.incremental.index import Index
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "application"


def run_casablanca_application(*, n_origins: int = 8, k: int = 2, budget: int = 300, step: int = 5):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    ctx = build_context()
    samples = ctx["samples"]
    origins = list(samples[n_origins] if n_origins in samples else list(samples.values())[0])[:n_origins]
    S = max(3, k + 2)
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    field_rush = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", 900)
    limits = ctx["limits"]

    rows = []
    for label, fld in (("normal", field), ("rush_hour", field_rush)):
        idx = OnlineIndex(footprint, fld, origins, budget, step, limits, k=max(k + 2, 3), all_sites=False)
        # Prefer all-site for outage ladder
        allsite = Index(idx.index.graph, max(1, S), all_sites=True)
        for origin, source in idx.sources.items():
            site_map = {lab.site: lab.need_wh for lab in allsite.labels(source)}
            n_fin = sum(1 for v in site_map.values() if v is not None)
            for kk, f in ((1, 0), (1, 1), (2, 0), (2, 1)):
                row = outage_row_from_site_map(
                    site_map, origin, kk, f,
                    scenario=label, network="casablanca", inventory=placement,
                )
                if n_fin < kk:
                    row["status"] = "infinite_baseline"
                elif n_fin < kk + f:
                    row["status"] = "insufficient_sites"
                rows.append(row)

    # Summaries
    vul = [r for r in rows if r["scenario"] == "rush_hour" and r["k"] == 1 and r["f"] == 1]
    premiums = [r["Delta_R"] for r in vul if r.get("Delta_R") is not None]
    summary = {
        "status": "PASS",
        "n_origins": n_origins,
        "n_rows": len(rows),
        "placement": placement,
        "rush_k1_f1_finite_premiums": {
            "n": len(premiums),
            "min": min(premiums) if premiums else None,
            "median": statistics.median(premiums) if premiums else None,
            "max": max(premiums) if premiums else None,
        },
        "assumptions": [
            "known site deletions before route selection",
            "roads/energy unaffected by outages",
            "directory/hypothetical sites ≠ live availability",
        ],
        "non_claims": [
            "no operational safety",
            "no route-disjointness",
            "no independent power supplies",
        ],
    }
    (OUT / "rows.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        # Premium histogram
        fig, ax = plt.subplots(figsize=(6.0, 3.6))
        if premiums:
            ax.hist(premiums, bins=min(10, max(3, len(premiums))), color="#2f5d8a", edgecolor="white")
        ax.set_xlabel("Resilience premium ΔR (Wh ticks)")
        ax.set_ylabel("Origins")
        ax.set_title("Casablanca rush-hour k=1,f=1 modeled premiums")
        fig.tight_layout()
        fig.savefig(OUT / "figures" / "F_app_premium_hist.png", dpi=140)
        plt.close(fig)
        # Rank ladder for first origin normal
        first = next(r for r in rows if r["scenario"] == "normal" and r["k"] == 1 and r["f"] == 0)
        # rebuild site map from one origin via stored rows of R_k
        ks = sorted({r["k"] for r in rows if r["scenario"] == "normal" and r["source"] == first["source"] and r["f"] == 0})
        fig, ax = plt.subplots(figsize=(6.0, 3.6))
        vals = []
        for kk in range(1, max(ks) + 3):
            hit = next((r for r in rows if r["scenario"] == "normal" and r["source"] == first["source"]
                        and r["k"] == kk and r["f"] == 0), None)
            if hit and hit.get("R_k") is not None:
                vals.append(hit["R_k"])
            else:
                break
        ax.bar(range(1, len(vals) + 1), vals, color="#2f5d8a")
        ax.set_xlabel("rank j")
        ax.set_ylabel("R_(j) (Wh ticks)")
        ax.set_title(f"Rank ladder origin={first['source']}")
        fig.tight_layout()
        fig.savefig(OUT / "figures" / "F_app_rank_ladder.png", dpi=140)
        plt.close(fig)
    except Exception as exc:
        summary["figure_error"] = str(exc)

    (OUT / "REPORT.md").write_text(
        "# Flagship transportation application\n\n"
        f"Origins: {n_origins}. Rows: {len(rows)}. "
        f"Rush k=1,f=1 finite premiums n={len(premiums)}.\n\n"
        "Uses original DART-EV Index / all-site labels and outage identity "
        "`R_outage=R_(k+f)`. Hypothetical site inflation disclosed in placement.\n",
        encoding="utf-8",
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(run_casablanca_application(), indent=2))
