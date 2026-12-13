"""STEP 15A application study: outage premiums on measured / authored inventories."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from dart_ev.certified.outage_resilience import (
    delta_r_from_ranks,
    outage_row_from_site_map,
    physical_sites,
    premium_interval_from_rank_intervals,
    site_threshold_map,
    worst_case_r_k_by_enumeration,
)
from dart_ev.certified.rank_certificates import build_rank_intervals
from dart_ev.incremental import Arc, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.energy import INF
from dart_ev.networks.synthetic_external import build_synthetic_external_graph

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "results" / "v2" / "step_15a_outage"


def resilience_fixture_graph(*, n_sites: int = 8, capacity: int = 80) -> Graph:
    """Author-owned multi-site DAG for redundancy distributions (not geographic).

    Topology: origin → hub → site_i sinks with increasing energy cost so
    order statistics are strict. Sites are distinct physical IDs 1001..
    """
    if n_sites < 2:
        raise ValueError("n_sites ≥ 2")
    # states: 0 origin, 1 hub, 2..n_sites+1 site terminals
    states = [("origin", 0), ("hub", 1)] + [(f"site{i}", 2) for i in range(n_sites)]
    arcs = [Arc(0, 0, 1, (2,))]
    terminals = []
    next_id = 1
    for i in range(n_sites):
        site_state = 2 + i
        # Cost grows with i so R_(j) is uniquely ordered.
        cost = 3 + 2 * i
        arcs.append(Arc(next_id, 1, site_state, (cost,)))
        next_id += 1
        terminals.append((site_state, 1001 + i))
    return Graph(Grid(0, 2, 1, capacity, 1), states, arcs, terminals)


def _summarize(rows: list[dict], key: str = "Delta_R") -> dict:
    vals = [r[key] for r in rows if r.get(key) is not None]
    if not vals:
        return {"n": 0, "finite_n": 0}
    return {
        "n": len(rows),
        "finite_n": len(vals),
        "min": min(vals),
        "median": statistics.median(vals),
        "max": max(vals),
        "mean": round(statistics.fmean(vals), 4),
    }


def run_enumeration_panel() -> dict:
    """Tiny oracle: enumeration worst-case equals R_(k+f)."""
    cases = []
    # demo: 2 sites
    g = demo_graph()
    for k, f in ((1, 0), (1, 1), (2, 0)):
        worst, identity, diag = worst_case_r_k_by_enumeration(g, 0, k, f)
        cases.append({
            "graph": "demo", "source": 0, "k": k, "f": f,
            "worst_R_k": worst, "R_outage_identity": identity,
            "match": diag["match"], "n_outage_sets": diag["n_outage_sets"],
        })
    # synthetic external: 3 sites
    g2, meta = build_synthetic_external_graph()
    sources = list(range(min(3, len(g2.states))))
    for source in sources:
        for k, f in ((1, 0), (1, 1), (1, 2), (2, 1)):
            worst, identity, diag = worst_case_r_k_by_enumeration(g2, source, k, f)
            cases.append({
                "graph": meta["network_id"], "source": source, "k": k, "f": f,
                "worst_R_k": worst, "R_outage_identity": identity,
                "match": diag["match"], "n_outage_sets": diag["n_outage_sets"],
            })
    # fixture S=6
    g3 = resilience_fixture_graph(n_sites=6)
    for k, f in ((1, 1), (2, 1), (2, 2), (3, 2)):
        worst, identity, diag = worst_case_r_k_by_enumeration(g3, 0, k, f)
        cases.append({
            "graph": "resilience_fixture_S6", "source": 0, "k": k, "f": f,
            "worst_R_k": worst, "R_outage_identity": identity,
            "match": diag["match"], "n_outage_sets": diag["n_outage_sets"],
        })
    return {
        "panel": "V_enumeration",
        "n_cases": len(cases),
        "n_match": sum(1 for c in cases if c["match"]),
        "all_match": all(c["match"] for c in cases),
        "cases": cases,
    }


def run_synthetic_application() -> dict:
    graph, meta = build_synthetic_external_graph()
    sites = sorted(physical_sites(graph))
    rows = []
    for source in range(len(graph.states)):
        site_map = site_threshold_map(graph, source)
        if not site_map:
            continue
        for k in (1, 2):
            for f in (0, 1, 2):
                if k + f > len(sites) + 1:
                    continue
                rows.append(outage_row_from_site_map(
                    site_map, source, k, f,
                    network=meta["network_id"],
                    network_class=meta.get("class"),
                    inventory="synthetic_external_v1_physical",
                ))
    return {
        "panel": "S_synthetic_external",
        "network_id": meta["network_id"],
        "n_physical_sites": len(sites),
        "site_ids": sites,
        "n_rows": len(rows),
        "rows": rows,
        "delta_summary_k1_f1": _summarize([r for r in rows if r["k"] == 1 and r["f"] == 1]),
        "disclosure": (
            "SYNTHETIC_STRESS network — not geographic city evidence. "
            "Outages are modeled site deletions known a priori."
        ),
    }


def run_fixture_application(*, n_sites: int = 8) -> dict:
    graph = resilience_fixture_graph(n_sites=n_sites)
    site_map = site_threshold_map(graph, 0)
    rows = []
    kf = [(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (3, 2), (4, 2)]
    for k, f in kf:
        rows.append(outage_row_from_site_map(
            site_map, 0, k, f,
            network="resilience_fixture",
            inventory="author_owned_fixture",
            hypothetical=False,
        ))
    # Certified premium intervals from exact site map (L=U).
    intervals = []
    k_max = n_sites
    ranks = build_rank_intervals(site_map, site_map, k_max)
    for k, f in kf:
        prem = premium_interval_from_rank_intervals(ranks, k, f)
        intervals.append({
            "k": k, "f": f, "lower": prem.lower, "upper": prem.upper,
            "status": prem.status, "note": prem.note,
        })
    return {
        "panel": "M_fixture",
        "n_physical_sites": n_sites,
        "site_ids": sorted(physical_sites(graph)),
        "site_thresholds": {str(s): v for s, v in sorted(site_map.items())},
        "n_rows": len(rows),
        "rows": rows,
        "premium_intervals": intervals,
        "delta_summary": _summarize(rows),
        "disclosure": (
            "Author-owned fixture for redundancy distributions. "
            "Not Casablanca / InTAS / field chargers."
        ),
    }


def run_casablanca_inventory_note() -> dict:
    """Record actual primary inventory cardinality; optional neighborhood probe."""
    csv_path = ROOT / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    n_primary = 0
    site_ids = []
    if csv_path.is_file():
        import csv
        with csv_path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                n_primary += 1
                site_ids.append(row.get("canonical_id") or row.get("source_id"))
    from dart_ev.networks.casablanca_local import resolve_casablanca_network_json, load_topology, neighborhood
    net = resolve_casablanca_network_json()
    neighborhood_probe = None
    if net is not None:
        topo = load_topology(net)
        stations = list(topo.get("stations") or [])
        # Prefer a station edge root; measure how many stations enter a depth-4 hood.
        root = None
        for st in stations:
            if st.get("edge") in (topo.get("roads") or {}):
                root = st["edge"]
                break
        if root is not None:
            for depth in (2, 4, 6):
                sub = neighborhood(topo, root, depth=depth)
                neighborhood_probe = {
                    "root": root,
                    "depth": depth,
                    "n_roads": len(sub["roads"]),
                    "n_stations": len(sub["stations"]),
                    "note": "Neighborhood probe only — not a city-scale outage campaign.",
                }
                if len(sub["stations"]) >= 2:
                    break
    return {
        "panel": "C_casablanca_inventory",
        "n_primary_snapped_sites": n_primary,
        "primary_site_ids": site_ids,
        "network_json_resolved": net is not None,
        "network_path": str(net) if net else None,
        "neighborhood_probe": neighborhood_probe,
        "application_status": (
            "INVENTORY_RECORDED"
            if n_primary
            else "MISSING_INVENTORY"
        ),
        "disclosure": (
            "Primary Casablanca inventory is geometry/directory-listed sites, "
            "not live availability. City-scale outage Index campaign not executed "
            "in 15A (neighborhoods typically have ≪ k+f stations). "
            "Redundancy distributions use synthetic + fixture panels; "
            "inventory cardinality scopes what city claims would require."
        ),
        "downloads": False,
    }


def _write_figures(fixture: dict, out: Path) -> list[str]:
    paths = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return paths

    rows = [r for r in fixture["rows"] if r["status"] == "ok" and r["Delta_R"] is not None]
    if not rows:
        return paths
    # Premium vs f for fixed k
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    for k in sorted({r["k"] for r in rows}):
        xs, ys = [], []
        for r in sorted((x for x in rows if x["k"] == k), key=lambda z: z["f"]):
            xs.append(r["f"])
            ys.append(r["Delta_R"])
        ax.plot(xs, ys, marker="o", label=f"k={k}")
    ax.set_xlabel("outage budget f (sites)")
    ax.set_ylabel("resilience premium ΔR (Wh ticks)")
    ax.set_title("Modeled outage premium — resilience fixture")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    p1 = out / "figures" / "F15A_premium_vs_f.png"
    p1.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p1, dpi=140)
    plt.close(fig)
    try:
        paths.append(str(p1.relative_to(ROOT)))
    except ValueError:
        paths.append(str(p1))

    # Threshold ladder
    thr = fixture.get("site_thresholds") or {}
    if thr:
        fig, ax = plt.subplots(figsize=(6.2, 3.8))
        sites = list(thr.keys())
        vals = [thr[s] for s in sites]
        ax.bar(range(1, len(vals) + 1), vals, color="#2f5d8a")
        ax.set_xlabel("order statistic rank j")
        ax.set_ylabel("R_(j) (Wh ticks)")
        ax.set_title("Exact rank ladder at fixture origin")
        fig.tight_layout()
        p2 = out / "figures" / "F15A_rank_ladder.png"
        fig.savefig(p2, dpi=140)
        plt.close(fig)
        try:
            paths.append(str(p2.relative_to(ROOT)))
        except ValueError:
            paths.append(str(p2))
    return paths


def write_report(bundle: dict, out: Path) -> Path:
    v = bundle["validation"]
    s = bundle["synthetic"]
    m = bundle["fixture"]
    c = bundle["casablanca"]
    lines = [
        "# STEP 15A — Outage-resilient charging accessibility",
        "",
        f"**Status:** `{bundle['status']}`",
        f"**15B physical reliability:** `{bundle['step_15b']}`",
        "",
        "## Model (explicit)",
        "",
        "Up to `f` distinct physical sites may be disabled; outages known before",
        "route selection; roads/times/energy unaffected. Then",
        "`R_outage(k,f)=R_(k+f)` and `ΔR=R_(k+f)-R_(k)` when both finite.",
        "",
        "Not a physical safety guarantee. No claim of route-disjointness,",
        "independent power supplies, correlated outages, queues, or en-route discovery.",
        "",
        "## Validation (enumeration)",
        "",
        f"- Cases: **{v['n_cases']}**; matches identity: **{v['n_match']}/{v['n_cases']}**",
        f"- All match: **{v['all_match']}**",
        "",
        "## Application panels",
        "",
        f"- Synthetic external (`{s['network_id']}`): {s['n_physical_sites']} sites, {s['n_rows']} rows",
        f"- Resilience fixture: {m['n_physical_sites']} sites, median ΔR={m['delta_summary'].get('median')}",
        f"- Casablanca primary inventory: {c['n_primary_snapped_sites']} snapped sites; "
        f"network resolved={c['network_json_resolved']}",
        "",
        "## Insights enabled by rank indexing",
        "",
        "A single all-site (or top-(k+f)) threshold query yields the entire outage",
        "ladder `R_(1)…R_(k+f)` without enumerating `C(S,f)` deletion scenarios at",
        "query time. Enumeration is used only for tiny validation.",
        "",
        "## Limitations",
        "",
        "1. Deterministic known-outage model only.",
        "2. Casablanca city-scale outage maps not executed (insufficient neighborhood "
        "station counts for meaningful k+f; no unauthorized downloads).",
        "3. Fixture / synthetic panels are not field reliability evidence.",
        "4. STEP 15B independently calibrated physical reliability is deferred.",
        "",
        "## Gate",
        "",
        "Outage metric implemented and verified under stated assumptions; "
        "application findings deposited; 15B deferred; no unsupported operational claims.",
        "",
    ]
    path = out / "REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_study(out_dir: Path | None = None) -> dict:
    out = Path(out_dir or OUT_DIR)
    out.mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)

    validation = run_enumeration_panel()
    synthetic = run_synthetic_application()
    fixture = run_fixture_application(n_sites=8)
    casablanca = run_casablanca_inventory_note()
    figures = _write_figures(fixture, out)

    status = "PASS" if validation["all_match"] else "FAIL"
    bundle = {
        "status": status,
        "step": "15A",
        "step_15b": "DEFERRED",
        "validation": validation,
        "synthetic": synthetic,
        "fixture": fixture,
        "casablanca": casablanca,
        "figures": figures,
        "assumptions": [
            "outages known before route selection",
            "up to f distinct physical sites disabled",
            "road transitions, travel times, energy costs unaffected",
            "site geometry ≠ live availability",
        ],
        "non_claims": [
            "no physical operational safety guarantee",
            "no correlated road/charger outage coverage",
            "no en-route failure discovery",
            "no queue/capacity/multi-stop/adaptive policy claims",
        ],
    }
    (out / "summary.json").write_text(json.dumps(bundle, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    # Flatten rows for analysis
    rows = []
    rows.extend(synthetic["rows"])
    rows.extend(fixture["rows"])
    (out / "rows.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    (out / "validation.json").write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    write_report(bundle, out)
    (out / "STATUS.md").write_text(
        f"# STEP 15A status\n\n`{status}` — validation all_match={validation['all_match']}; "
        f"15B DEFERRED.\n",
        encoding="utf-8",
    )
    return bundle


if __name__ == "__main__":
    result = run_study()
    print(json.dumps({"status": result["status"], "validation_match": result["validation"]["all_match"],
                      "figures": result["figures"]}, indent=2))
