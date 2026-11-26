"""Conditional time-accessibility diagnostic (Prompt 02 §5)."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.pilot.run_v2 import _energy_params_v2, _stage2_cfg
from dart_ev.routing.paths import shortest_by_weight, score_path
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def _Tk(times: list[float], k: int) -> float:
    finite = sorted(t for t in times if np.isfinite(t))
    if len(finite) < k:
        return float("inf")
    return float(finite[k - 1])


def run_time_accessibility(
    *,
    force: bool = False,
    max_destinations: int | None = None,
) -> dict[str, Any]:
    cfg = _stage2_cfg()
    out_dir = project_root() / "results" / "stage2"
    out_csv = out_dir / "time_accessibility_rows.csv"
    out_json = out_dir / "time_accessibility_summary.json"
    if out_csv.is_file() and out_json.is_file() and not force:
        return json.loads(out_json.read_text(encoding="utf-8"))

    alt = cfg.get("alternative_hypothesis", {})
    k = int(alt.get("k", 2))
    # Bounded grid for compute budget (still covers operational band)
    budgets = [0.15, 0.30, 0.50, 0.80]
    b = float(cfg.get("safety_margin", {}).get("primary_b_fraction", 0.05))
    profile = cfg.get("vehicles", {}).get("primary_profile")
    inventory_version = str(cfg.get("charging", {}).get("inventory_version", "stage2_partial_v1"))
    scenarios = cfg.get("scenarios", {}).get("development", [])
    departures = cfg.get("departures_seconds", [900, 1500, 2100])

    sample = json.loads((project_root() / "results" / "stage1" / "pilot_od_sample.json").read_text(encoding="utf-8"))
    development = [d for d in sample.get("development", []) if not d.get("holdout")]
    dests = {d["dest_edge"]: d for d in development}
    dest_list = sorted(dests.values(), key=lambda x: str(x["dest_edge"]))
    if max_destinations is not None:
        dest_list = dest_list[:max_destinations]

    graph = get_cached_graph()
    energy_params, usable = _energy_params_v2(profile, cfg)
    sites = load_sites_for_profile(profile, conservative=True, inventory_version=inventory_version)

    # Precompute free-flow continuation paths once per (dest, site)
    ff_model = EdgeCostModel(graph, scenario_bins={})

    def w_fft(_u, v, _d):
        return graph.edges[v].free_flow_time_s

    path_cache: dict[tuple[str, str], list[str]] = {}
    for item in dest_list:
        v = item["dest_edge"]
        for site in sites:
            se = str(site.get("snapped_edge") or "")
            if not se or se not in graph.edges:
                continue
            key = (v, se)
            if key in path_cache:
                continue
            if v == se:
                path_cache[key] = []
                continue
            p = shortest_by_weight(graph, v, se, w_fft)
            if not p:
                path_cache[key] = []
                continue
            path_cache[key] = list(p[1:]) if p[0] == v else list(p)

    rows: list[dict[str, Any]] = []
    t0 = time.time()
    for scenario in scenarios:
        logger.info("time-accessibility scenario=%s dests=%d", scenario, len(dest_list))
        bins = load_scenario_cost_bins(scenario)
        cost = EdgeCostModel(graph, scenario_bins=bins)
        for item in dest_list:
            v = item["dest_edge"]
            for depart_t in departures:
                snap = cost.build_snapshot(float(depart_t))
                for soc in budgets:
                    B = usable * max(0.0, soc - b)
                    site_tt = {"free_flow": [], "causal": [], "realized": []}
                    for site in sites:
                        se = str(site.get("snapped_edge") or "")
                        sid = str(site.get("canonical_id"))
                        if not se or se not in graph.edges:
                            for m in site_tt:
                                site_tt[m].append(float("inf"))
                            continue
                        edges = path_cache.get((v, se), [])
                        for mode, model, snap_arg in [
                            ("free_flow", ff_model, None),
                            ("causal", cost, snap),
                            ("realized", cost, None),
                        ]:
                            if not edges and v != se:
                                site_tt[mode].append(float("inf"))
                                continue
                            if not edges:
                                # already at site
                                site_tt[mode].append(0.0)
                                continue
                            trav, e = score_path(
                                edges, float(depart_t), model, energy_params, mode=mode, snapshot=snap_arg
                            )
                            if trav.status != "ok" or e > B + 1e-9:
                                site_tt[mode].append(float("inf"))
                            else:
                                site_tt[mode].append(trav.total_time_s)
                    rows.append(
                        {
                            "dest_edge": v,
                            "od_id_example": item.get("od_id"),
                            "scenario": scenario,
                            "departure_s": depart_t,
                            "profile": profile,
                            "k": k,
                            "budget_soc": soc,
                            "B_kwh": B,
                            "T_k_freeflow_s": _Tk(site_tt["free_flow"], k),
                            "T_k_causal_s": _Tk(site_tt["causal"], k),
                            "T_k_realized_s": _Tk(site_tt["realized"], k),
                            "n_sites": len(sites),
                            "finite_causal": np.isfinite(_Tk(site_tt["causal"], k)),
                            "finite_realized": np.isfinite(_Tk(site_tt["realized"], k)),
                        }
                    )

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)

    dec = alt.get("decision", {})
    dest_frac_req = float(dec.get("dest_regime_variation_fraction", 0.20))
    rel = float(dec.get("dest_tt_rel_diff", 0.10))
    abs_s = float(dec.get("dest_tt_abs_s", 60))
    cov_min = float(dec.get("coverage_min", 0.80))

    primary_soc = 0.30
    sub = df[np.isclose(df["budget_soc"], primary_soc)]
    dest_ids = list(sub["dest_edge"].unique())
    numer = 0
    covered = 0
    for dest in dest_ids:
        ddf = sub[sub["dest_edge"] == dest]
        vals = ddf["T_k_causal_s"].replace([np.inf, -np.inf], np.nan).dropna()
        if len(vals) == 0:
            continue
        covered += 1
        if len(vals) < 2:
            continue
        base = float(vals.min())
        spread = float(vals.max() - vals.min())
        if base > 0 and spread >= abs_s and spread / base >= rel:
            numer += 1
    coverage = covered / len(dest_ids) if dest_ids else 0.0
    dest_signal = (numer / len(dest_ids)) >= dest_frac_req if dest_ids else False

    # Causal vs freeflow regret at primary budget
    sub2 = sub.replace([np.inf, -np.inf], np.nan).dropna(subset=["T_k_causal_s", "T_k_freeflow_s"])
    regret = (sub2["T_k_causal_s"] - sub2["T_k_freeflow_s"]) if not sub2.empty else pd.Series(dtype=float)

    summary = {
        "status": "ok",
        "elapsed_s": time.time() - t0,
        "n_rows": len(df),
        "n_destinations": len(dest_ids),
        "max_destinations_cap": max_destinations,
        "primary_budget_soc": primary_soc,
        "destinations_with_regime_variation": numer,
        "destination_variation_fraction": numer / len(dest_ids) if dest_ids else 0.0,
        "destination_coverage": coverage,
        "coverage_ok": coverage >= cov_min,
        "destination_variation_signal": dest_signal,
        "median_causal_minus_freeflow_s": float(regret.median()) if len(regret) else None,
        "criteria": dec,
        "rows_csv": str(out_csv),
        "path_method": "shared_freeflow_geometry_scored_under_modes",
        "note": "Estimate under fixed continuation geometries; not exact time-dependent optimum. Documented partial inventory.",
    }
    atomic_write_json(out_json, summary)
    # Also write report JSON companion
    atomic_write_json(project_root() / "reports" / "stage2" / "TIME_ACCESSIBILITY_DIAGNOSTIC.json", summary)
    return summary
