"""Critical SOC thresholds (Prompt 05 §4.4): E_fast / E_min per site and estimator field."""
from __future__ import annotations

import json
import logging
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from dart_ev.accessibility.rcsp import (
    minimum_energy_path,
    order_statistic_Tk,
    unconstrained_fastest_path,
)
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.stage5.cost_bins import background_paths, load_stage5_cost_model
from dart_ev.stage5.estimators import F5Field, _f6_observation_at_t0
from dart_ev.stage5.horizon import load_stage5_config
from dart_ev.stage5.vehroute_parse import BackgroundTraversalIndex
from dart_ev.traffic.costs import EdgeCostModel
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

EVAL_ESTIMATORS = ("F1", "F5", "F6")
P_AUX_SENSITIVITY = (0.3, 0.8, 1.5)


def _freeze_doc() -> dict[str, Any]:
    p = project_root() / "results" / "stage5" / "freeze.json"
    return json.loads(p.read_text(encoding="utf-8"))


def _resolve_background_phase(seed: int, scenario: str) -> tuple[str, int] | None:
    root = project_root() / "results" / "stage5" / "simulations"
    for phase in ("primary_test", "calibration", "training"):
        ed = root / phase / f"seed_{seed}" / scenario / f"{scenario}_edgedata.xml"
        if ed.is_file() and ed.stat().st_size > 0:
            return phase, seed
    # fallback: calibration seed for any test seed
    if (root / "calibration" / "seed_20261213" / scenario / f"{scenario}_edgedata.xml").is_file():
        return "calibration", 20261213
    if (root / "training" / "seed_20261211" / scenario / f"{scenario}_edgedata.xml").is_file():
        return "training", 20261211
    return None


def _energy_factory(graph, alpha: float, p_aux: float, time_of: Callable[[str], float]):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        meta = graph.edges[eid]
        return ep.edge_energy_kwh(meta.length_m, time_of(eid))

    return energy_of


def _time_fn_for_estimator(
    estimator: str,
    *,
    graph,
    cost: EdgeCostModel,
    f5: F5Field,
    scenario: str,
    t0: float,
    cfg: dict[str, Any],
    trav_idx: BackgroundTraversalIndex | None,
    f6_lambda: float,
    f6_theta: float,
) -> Callable[[str], float]:
    """Memoized per-edge travel times for repeated shortest-path queries."""
    age = float(cfg["traffic"]["causal_max_observation_age_s"])
    snap = cost.build_snapshot(t0, max_age_s=age)
    cache: dict[str, float] = {}

    def _memo(fn: Callable[[str], float]) -> Callable[[str], float]:
        def wrapped(eid: str) -> float:
            if eid not in cache:
                cache[eid] = fn(eid)
            return cache[eid]

        return wrapped

    if estimator == "F1":

        def time_f1(eid: str) -> float:
            tt, _, _ = snap.travel_time(eid, graph.edges[eid].free_flow_time_s)
            return tt

        return _memo(time_f1)

    if estimator == "F5":

        def time_f5(eid: str) -> float:
            tt, _, _, _ = f5.lookup(scenario, eid, t0, graph.edges[eid].free_flow_time_s)
            return tt

        return _memo(time_f5)

    if estimator == "F6":

        def time_f6(eid: str) -> float:
            ff = graph.edges[eid].free_flow_time_s
            h, _imp, _lvl, _n = f5.lookup(scenario, eid, t0, ff)
            o, q, age_s, rec = _f6_observation_at_t0(cost, eid, t0, age)
            w = 0.0
            if o is not None and q > 0 and rec is not None and rec.valid:
                support_w = q / (q + f6_lambda) if f6_lambda >= 0 else 0.0
                age_w = math.exp(-(age_s or 0.0) / f6_theta) if f6_theta > 0 else 0.0
                w = support_w * age_w
            if w <= 0.0 or o is None or not math.isfinite(o) or o <= 0:
                return h
            return w * o + (1.0 - w) * h

        return _memo(time_f6)

    raise ValueError(f"unsupported_estimator:{estimator}")


def _soc_threshold(energy_kwh: float, b_frac: float, capacity_kwh: float) -> float:
    if not math.isfinite(energy_kwh):
        return float("nan")
    return b_frac + energy_kwh / capacity_kwh


def _percentiles(vals: list[float]) -> dict[str, float]:
    a = np.asarray([v for v in vals if math.isfinite(v)], dtype=float)
    if a.size == 0:
        return {}
    qs = [5, 10, 25, 50, 75, 90, 95]
    out = {f"p{q}": float(np.percentile(a, q)) for q in qs}
    out["n"] = int(a.size)
    out["mean"] = float(np.mean(a))
    return out


def _fraction_below(vals: list[float], threshold: float) -> float | None:
    a = [v for v in vals if math.isfinite(v)]
    if not a:
        return None
    return float(sum(1 for v in a if v < threshold) / len(a))


def run_critical_soc(*, seed: int = 20261201, force: bool = False) -> dict[str, Any]:
    """Compute critical SOC table and summary for frozen primary destinations."""
    root = project_root()
    out_csv = root / "results" / "stage5_1" / "legacy_soc_replay" / "critical_soc.csv"
    summary_path = out_csv.with_name("critical_soc_summary.json")
    report_path = root / "reports" / "stage5_1" / "LEGACY_SOC_REPLAY.md"

    if out_csv.is_file() and summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    cfg = load_stage5_config()
    freeze = _freeze_doc()
    dests = list(freeze["primary_destinations"])
    scenarios = list(cfg["split"]["scenarios"])
    departures = list(cfg["split"]["departures_seconds"])
    alpha = float(cfg["energy"]["alpha_kwh_per_km"])
    p_aux = float(cfg["energy"]["p_aux_kw"])
    capacity = float(cfg["vehicle"]["usable_capacity_kwh"])
    departure_soc = float(cfg["vehicle"]["continuation_soc"])
    b_frac = float(cfg["vehicle"]["safety_margin"])
    deadlines = [int(d) * 60 for d in cfg["deadlines_minutes"]]

    f5_path = root / "results" / "stage5" / "training" / "f5_field" / "f5_field.json"
    if not f5_path.is_file():
        return {"status": "blocked", "reason": "missing_f5_field"}
    f5 = F5Field.load(f5_path)

    f6_locked = root / "results" / "stage5" / "calibration" / "f6_locked.json"
    f6_lambda = float(cfg["estimators"]["F6_default_lambda_veh_s"])
    f6_theta = float(cfg["estimators"]["F6_default_theta_s"])
    if f6_locked.is_file():
        doc = json.loads(f6_locked.read_text(encoding="utf-8"))
        f6_lambda = float(doc.get("lambda_veh_s", f6_lambda))
        f6_theta = float(doc.get("theta_s", f6_theta))

    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"],
        conservative=True,
        inventory_version=cfg["inventory"]["version"],
    )

    graph = get_cached_graph()
    rows: list[dict[str, Any]] = []
    t0_run = time.time()

    # P_aux sensitivity: 2 dests per regime × first departure
    paux_cases: list[tuple[str, str, int]] = []
    for i, sc in enumerate(scenarios):
        if i < len(dests):
            paux_cases.append((dests[i], sc, int(departures[0])))
        if i + 1 < len(dests):
            paux_cases.append((dests[i + 1], sc, int(departures[0])))

    cost_cache: dict[tuple[str, int, str], tuple[EdgeCostModel, BackgroundTraversalIndex | None, str]] = {}

    for scenario in scenarios:
        bg = _resolve_background_phase(seed, scenario)
        if bg is None:
            logger.warning("no background for scenario=%s seed=%s", scenario, seed)
            continue
        phase, bg_seed = bg
        key = (phase, bg_seed, scenario)
        if key not in cost_cache:
            cost = load_stage5_cost_model(graph, phase, bg_seed, scenario, cfg=cfg)
            bp = background_paths(phase, bg_seed, scenario)
            trav = (
                BackgroundTraversalIndex.from_vehroute(bp["vehroute"]) if bp["vehroute"].is_file() else None
            )
            cost_cache[key] = (cost, trav, phase)
        cost, trav_idx, phase_used = cost_cache[key]

        for dest in dests:
            for dep in departures:
                t0 = float(dep)
                for est in EVAL_ESTIMATORS:
                    time_of = _time_fn_for_estimator(
                        est,
                        graph=graph,
                        cost=cost,
                        f5=f5,
                        scenario=scenario,
                        t0=t0,
                        cfg=cfg,
                        trav_idx=trav_idx,
                        f6_lambda=f6_lambda,
                        f6_theta=f6_theta,
                    )
                    e_base = _energy_factory(graph, alpha, p_aux, time_of)

                    site_soc_fast: list[float] = []
                    site_soc_min: list[float] = []
                    site_times: dict[str, float] = {}

                    for site in sites:
                        sid = str(site["canonical_id"])
                        se = str(site.get("snapped_edge") or "")
                        if not se or se not in graph.edges:
                            rows.append(
                                {
                                    "dest_edge": dest,
                                    "scenario": scenario,
                                    "departure_s": int(dep),
                                    "estimator": est,
                                    "seed": seed,
                                    "background_phase": phase_used,
                                    "site_id": sid,
                                    "site_edge": se,
                                    "status": "site_unreachable",
                                    "E_fast_kwh": float("nan"),
                                    "E_min_kwh": float("nan"),
                                    "soc_fast": float("nan"),
                                    "soc_min": float("nan"),
                                    "T_site_s": float("nan"),
                                }
                            )
                            continue

                        pr_fast = unconstrained_fastest_path(
                            graph, dest, se, time_of=time_of, energy_of=e_base
                        )
                        pr_min = minimum_energy_path(graph, dest, se, energy_of=e_base, time_of=time_of)

                        # The snapshot solver uses continuation edges. The physical
                        # endpoints travel the whole origin edge, even for origin==site.
                        origin_time = time_of(dest)
                        origin_energy = e_base(dest)
                        fast_energy = pr_fast.energy_kwh + origin_energy
                        min_energy = pr_min.energy_kwh + origin_energy
                        fast_time = pr_fast.time_s + origin_time
                        min_time = pr_min.time_s + origin_time
                        sf = _soc_threshold(fast_energy, b_frac, capacity)
                        sm = _soc_threshold(min_energy, b_frac, capacity)
                        if not (math.isfinite(sm) and math.isfinite(sf)):
                            classification = "unreachable"
                        elif sm > departure_soc + 1e-9:
                            classification = "infeasible"
                        elif sf > departure_soc + 1e-9:
                            classification = "binding"
                        else:
                            classification = "nonbinding"

                        site_soc_fast.append(sf)
                        site_soc_min.append(sm)
                        site_times[sid] = fast_time if pr_fast.status == "ok" else float("inf")

                        rows.append(
                            {
                                "dest_edge": dest,
                                "scenario": scenario,
                                "departure_s": int(dep),
                                "estimator": est,
                                "seed": seed,
                                "background_phase": phase_used,
                                "site_id": sid,
                                "site_edge": se,
                                "status": classification,
                                "E_fast_kwh": fast_energy,
                                "E_min_kwh": min_energy,
                                "path_fast_time_s": fast_time,
                                "path_min_energy_time_s": min_time,
                                "soc_fast": sf,
                                "soc_min": sm,
                                "soc_fast_exceeds_1": bool(math.isfinite(sf) and sf > 1.0),
                                "soc_min_exceeds_1": bool(math.isfinite(sm) and sm > 1.0),
                                "T_site_s": fast_time,
                                "b_soc_fraction": b_frac,
                                "capacity_kwh": capacity,
                                "alpha_kwh_per_km": alpha,
                                "p_aux_kw": p_aux,
                            }
                        )

                    finite_fast = sorted(x for x in site_soc_fast if math.isfinite(x))
                    finite_min = sorted(x for x in site_soc_min if math.isfinite(x))
                    gap_width = float("nan")
                    if finite_fast and finite_min:
                        gap_width = max(0.0, max(finite_fast) - min(finite_min))

                    rows.append(
                        {
                            "dest_edge": dest,
                            "scenario": scenario,
                            "departure_s": int(dep),
                            "estimator": est,
                            "seed": seed,
                            "background_phase": phase_used,
                            "site_id": "__case_k1_fast__",
                            "site_edge": "",
                            "status": "aggregate",
                            "soc_fast_k1": finite_fast[0] if finite_fast else float("nan"),
                            "soc_min_k1": finite_min[0] if finite_min else float("nan"),
                            "soc_fast_k2": finite_fast[1] if len(finite_fast) > 1 else float("nan"),
                            "soc_min_k2": finite_min[1] if len(finite_min) > 1 else float("nan"),
                            "T1_s": order_statistic_Tk(site_times, 1),
                            "T2_s": order_statistic_Tk(site_times, 2),
                            "fast_min_gap_soc": gap_width,
                            **{
                                f"deadline_{d // 60}min_success_k2": int(
                                    sum(1 for t in site_times.values() if math.isfinite(t) and t <= d) >= 2
                                )
                                for d in deadlines
                            },
                        }
                    )

                    if (dest, scenario, int(dep)) in paux_cases:
                        for pa in P_AUX_SENSITIVITY:
                            e_pa = _energy_factory(graph, alpha, pa, time_of)
                            extras: list[float] = []
                            for site in sites:
                                se = str(site.get("snapped_edge") or "")
                                if not se or se not in graph.edges:
                                    continue
                                pr = unconstrained_fastest_path(
                                    graph, dest, se, time_of=time_of, energy_of=e_pa
                                )
                                if pr.status == "ok" and math.isfinite(pr.energy_kwh):
                                    extras.append(_soc_threshold(pr.energy_kwh + e_pa(dest), b_frac, capacity))
                            rows.append(
                                {
                                    "dest_edge": dest,
                                    "scenario": scenario,
                                    "departure_s": int(dep),
                                    "estimator": est,
                                    "seed": seed,
                                    "background_phase": phase_used,
                                    "site_id": "__p_aux_sensitivity__",
                                    "p_aux_kw": pa,
                                    "status": "p_aux_note",
                                    "soc_fast_k1_paux": min(extras) if extras else float("nan"),
                                    "soc_fast_median_paux": float(np.median(extras)) if extras else float("nan"),
                                    "note": "engineering sensitivity; not measured battery",
                                }
                            )

    df = pd.DataFrame(rows)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)

    site_df = df[df["site_edge"].fillna("").ne("")]
    agg_df = df[df["site_id"].astype(str).str.startswith("__case")]
    k1_fast = agg_df["soc_fast_k1"].dropna().tolist() if "soc_fast_k1" in agg_df.columns else []
    k1_min = agg_df["soc_min_k1"].dropna().tolist() if "soc_min_k1" in agg_df.columns else []
    k2_fast = agg_df["soc_fast_k2"].dropna().tolist() if "soc_fast_k2" in agg_df.columns else []
    k2_min = agg_df["soc_min_k2"].dropna().tolist() if "soc_min_k2" in agg_df.columns else []

    energy_binding = bool(site_df["status"].eq("binding").any())
    nonbinding_note = (
        f"Modeled route feasibility at departure SOC {departure_soc:.0%}: "
        f"{site_df['status'].value_counts().to_dict()}. These are legacy snapshot fields and a geometry-based surrogate."
    )

    summary = {
        "status": "ok",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_s": round(time.time() - t0_run, 2),
        "seed": seed,
        "n_destinations": len(dests),
        "n_scenarios": len(scenarios),
        "n_departures": len(departures),
        "estimators": list(EVAL_ESTIMATORS),
        "b_soc_fraction": b_frac,
        "capacity_kwh": capacity,
        "departure_soc": departure_soc,
        "alpha_kwh_per_km": alpha,
        "p_aux_kw_default": p_aux,
        "p_aux_sensitivity_kw": list(P_AUX_SENSITIVITY),
        "n_rows": int(len(df)),
        "percentiles_soc_fast_site": _percentiles(site_df["soc_fast"].tolist()) if "soc_fast" in site_df else {},
        "percentiles_soc_min_site": _percentiles(site_df["soc_min"].tolist()) if "soc_min" in site_df else {},
        "percentiles_soc_fast_k1": _percentiles(k1_fast),
        "percentiles_soc_min_k1": _percentiles(k1_min),
        "percentiles_soc_fast_k2": _percentiles(k2_fast),
        "percentiles_soc_min_k2": _percentiles(k2_min),
        "fraction_site_soc_min_below": {
            "0.15": _fraction_below(site_df["soc_min"].tolist(), 0.15) if "soc_min" in site_df else None,
            "0.20": _fraction_below(site_df["soc_min"].tolist(), 0.20) if "soc_min" in site_df else None,
            "0.30": _fraction_below(site_df["soc_min"].tolist(), 0.30) if "soc_min" in site_df else None,
        },
        "fraction_site_soc_fast_below": {
            "0.15": _fraction_below(site_df["soc_fast"].tolist(), 0.15) if "soc_fast" in site_df else None,
            "0.20": _fraction_below(site_df["soc_fast"].tolist(), 0.20) if "soc_fast" in site_df else None,
            "0.30": _fraction_below(site_df["soc_fast"].tolist(), 0.30) if "soc_fast" in site_df else None,
        },
        "max_soc_min": float(site_df["soc_min"].max()) if "soc_min" in site_df and not site_df.empty else None,
        "max_soc_fast": float(site_df["soc_fast"].max()) if "soc_fast" in site_df and not site_df.empty else None,
        "energy_binding_at_soc30": energy_binding,
        "scope_note": nonbinding_note,
        "outputs": {
            "csv": str(out_csv.relative_to(root)),
            "summary": str(summary_path.relative_to(root)),
            "report": str(report_path.relative_to(root)),
        },
    }

    atomic_write_json(summary_path, summary)
    _write_report(report_path, summary, df, freeze)
    return summary


def _write_report(path: Path, summary: dict[str, Any], df: pd.DataFrame, freeze: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Critical SOC and partial inventory (Stage 5)",
        "",
        f"Generated: {summary.get('generated_utc')}",
        "",
        "## Parameters",
        f"- Terminal safety reserve **b** = **{summary['b_soc_fraction']:.3f}**",
        f"- Usable capacity **C** = {summary['capacity_kwh']} kWh (Dacia representative)",
        f"- α = {summary['alpha_kwh_per_km']} kWh/km; P_aux = {summary['p_aux_kw_default']} kW (default)",
        f"- Primary Type2 sites: {', '.join(freeze.get('site_ids', []))}",
        "",
        "## Definition (Prompt 05 §4.4)",
        "- `SOC_fast = b + E_fast/C` on unconstrained fastest path (time-optimal, min-energy tie-break).",
        "- `SOC_min = b + E_min/C` on unconstrained minimum-energy path.",
        "- Case aggregates report k-th smallest site thresholds and T1/T2 travel-time order statistics.",
        "",
        "## Distribution highlights",
        f"- Site-level SOC_min percentiles: `{json.dumps(summary.get('percentiles_soc_min_site', {}))}`",
        f"- Case k=1 SOC_min percentiles: `{json.dumps(summary.get('percentiles_soc_min_k1', {}))}`",
        f"- Fraction of site SOC_min below 15%/20%/30%: {summary.get('fraction_site_soc_min_below')}",
        "",
        "## Energy binding",
        summary.get("scope_note", ""),
        "",
        "## P_aux engineering sensitivity",
        f"Tested P_aux ∈ {summary.get('p_aux_sensitivity_kw')} on a frozen subset "
        "(two destinations per regime at first departure). Rows tagged `__p_aux_sensitivity__` in "
        "`results/stage5_1/legacy_soc_replay/critical_soc.csv`. This adjusts the routing surrogate using engineering assumptions.",
        "",
        "## Inventory uncertainty",
        "Three documented Type2-compatible sites with directory-listed coordinates and snap uncertainty "
        "(see `snap_sensitivity.py` / `site_snap_candidates.csv`). No claim of live charger availability.",
        "",
        "## Files",
        "- `results/stage5_1/legacy_soc_replay/critical_soc.csv`",
        "- `results/stage5_1/legacy_soc_replay/critical_soc_summary.json`",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
