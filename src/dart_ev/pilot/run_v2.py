"""Stage 2 corrected pilot: F-at-each-SOC, matched pairs, predicted vs realized."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.routing.paths import build_candidate_pool, unique_path_count
from dart_ev.routing.replay import replay_journey
from dart_ev.routing.reserve import ContinuationCache, clear_continuation_cache, compute_Ak, compute_Qk, compute_Rk
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


def _stage2_cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage2.yaml").read_text(encoding="utf-8"))


def _energy_params_v2(profile_id: str, cfg: dict) -> tuple[EnergyParams, float]:
    data = load_profiles()
    usable = float(data["profiles"][profile_id]["usable_capacity_kwh"])
    # Primary frozen surrogate from stage2.yaml (Stage01 fit disclosed)
    primary = cfg.get("energy", {}).get("primary_profile_surrogate", {})
    if profile_id == cfg.get("vehicles", {}).get("primary_profile"):
        return EnergyParams(float(primary.get("alpha_kwh_per_km", 0.117249)), float(primary.get("p_aux_kw", 0.0))), usable
    # Secondary: profile defaults (not Stage01 shared fit)
    d = data.get("energy_surrogate_defaults", {}).get(profile_id, {})
    return EnergyParams(float(d.get("alpha_kwh_per_km", 0.17)), float(d.get("p_aux_kw", 1.0))), usable


def _named(pool, generator: str):
    return next((c for c in pool if c.generator == generator), None)


def _score_candidate(
    cand,
    *,
    graph,
    cost_model,
    energy_params,
    sites,
    depart_t,
    k,
    b,
    usable,
    pred_mode: str,
    snapshot,
    cache: ContinuationCache,
    inventory_version: str,
) -> dict[str, Any]:
    route = list(cand.edges)
    pred = replay_journey(
        graph,
        cost_model,
        energy_params,
        route,
        depart_t,
        sites=sites,
        k=k,
        b_fraction=b,
        usable_capacity_kwh=usable,
        mode=pred_mode,
        snapshot=snapshot,
        cache=cache,
        inventory_version=inventory_version,
    )
    realized = replay_journey(
        graph,
        cost_model,
        energy_params,
        route,
        depart_t,
        sites=sites,
        k=k,
        b_fraction=b,
        usable_capacity_kwh=usable,
        mode="realized",
        cache=cache,
        inventory_version=inventory_version,
    )
    energies = [s.get("continuation_energy_kwh", float("inf")) for s in pred.site_records]
    finite = sorted(x for x in energies if x < float("inf"))
    a1 = finite[0] if len(finite) >= 1 else float("inf")
    a2 = finite[1] if len(finite) >= 2 else float("inf")
    ak = compute_Ak(energies, k)
    rk = compute_Rk(ak, b, usable)
    qk = compute_Qk(pred.route_energy_kwh, rk, usable)
    return {
        "path_id": cand.path_id,
        "generator": cand.generator,
        "route_edges": route,
        "pred_status": pred.traversal_status,
        "pred_legal": pred.legal,
        "pred_tt_s": pred.predicted_travel_time_s,
        "pred_energy_kwh": pred.route_energy_kwh,
        "pred_Qk": qk,
        "pred_Qk_percent": qk * 100 if qk < float("inf") else float("inf"),
        "pred_Ak": ak,
        "pred_prefix_ok": pred.prefix_ok,
        "pred_imputed_fraction": pred.imputed_fraction,
        "A1_kwh": a1,
        "A2_kwh": a2,
        "A2_minus_A1_kwh": (a2 - a1) if len(finite) >= 2 else float("nan"),
        "realized_status": realized.traversal_status,
        "realized_tt_s": realized.predicted_travel_time_s,
        "realized_energy_kwh": realized.route_energy_kwh,
        "realized_Qk": realized.Qk_soc_fraction,
        "realized_prefix_ok": realized.prefix_ok,
        "site_records": pred.site_records,
    }


def run_pilot_v2(
    *,
    force: bool = False,
    smoke_n: int | None = None,
    max_ods: int | None = None,
) -> dict[str, Any]:
    cfg = _stage2_cfg()
    out_dir = project_root() / "results" / "stage2"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "pilot_outcomes.csv"
    cand_csv = out_dir / "candidate_table.csv"
    frontier_csv = out_dir / "g6_frontier.csv"
    summary_path = out_dir / "pilot_outcomes_summary.json"
    if out_csv.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {"status": "cached"}

    sample = json.loads((project_root() / "results" / "stage1" / "pilot_od_sample.json").read_text(encoding="utf-8"))
    development_ods = sorted(
        [d for d in sample.get("development", []) if not d.get("holdout")],
        key=lambda x: str(x.get("od_id")),
    )
    if smoke_n is not None:
        development_ods = development_ods[:smoke_n]
    elif max_ods is not None:
        development_ods = development_ods[:max_ods]

    graph = get_cached_graph()
    profiles = cfg.get("vehicles", {}).get("stage2_run_profiles") or [
        cfg.get("vehicles", {}).get("primary_profile")
    ]
    scenarios = cfg.get("scenarios", {}).get("development", [])
    departures = cfg.get("departures_seconds", [900, 1500, 2100])
    k_vals = cfg.get("redundancy_k", [1, 2])
    b = float(cfg.get("safety_margin", {}).get("primary_b_fraction", 0.05))
    cap = int(cfg.get("routing", {}).get("candidate_cap", 6))
    wt = float(cfg.get("routing", {}).get("weighted_time_energy", {}).get("w_time", 0.7))
    we = float(cfg.get("routing", {}).get("weighted_time_energy", {}).get("w_energy", 0.3))
    tscale = float(cfg.get("routing", {}).get("weighted_time_energy", {}).get("time_scale_s", 3600.0))
    escale = float(cfg.get("routing", {}).get("weighted_time_energy", {}).get("energy_scale_kwh", 1.0))
    soc_grid = [float(x) / 100.0 for x in cfg.get("soc_grid_percent", [])]
    tt_cap = float(cfg.get("gates", {}).get("G6_time_penalty_fraction", 0.10))
    inventory_version = str(cfg.get("charging", {}).get("inventory_version", "stage2_partial_v1"))

    outcome_rows: list[dict[str, Any]] = []
    candidate_rows: list[dict[str, Any]] = []
    frontier_rows: list[dict[str, Any]] = []
    t0 = time.time()

    for scenario in scenarios:
        logger.info("Stage2 pilot scenario=%s ods=%d", scenario, len(development_ods))
        clear_continuation_cache()
        bins = load_scenario_cost_bins(scenario)
        cost_model = EdgeCostModel(graph, scenario_bins=bins)
        pool_cache: dict[tuple, Any] = {}

        for oi, item in enumerate(development_ods):
            if oi % 10 == 0:
                logger.info(
                    "scenario=%s progress=%d/%d outcomes=%d elapsed=%.1fs",
                    scenario,
                    oi,
                    len(development_ods),
                    len(outcome_rows),
                    time.time() - t0,
                )
            o, d = item["origin_edge"], item["dest_edge"]
            for depart_t in departures:
                for profile_id in profiles:
                    energy_params, usable = _energy_params_v2(profile_id, cfg)
                    sites = load_sites_for_profile(
                        profile_id,
                        conservative=True,
                        inventory_version=inventory_version,
                    )
                    snapshot = cost_model.build_snapshot(float(depart_t))
                    pkey = (o, d, int(depart_t), profile_id)
                    if pkey not in pool_cache:
                        pool_cache[pkey] = build_candidate_pool(
                            graph,
                            o,
                            d,
                            float(depart_t),
                            cost_model,
                            energy_params,
                            cap=cap,
                            w_time=wt,
                            w_energy=we,
                            time_scale_s=tscale,
                            energy_scale_kwh=escale,
                            snapshot=snapshot,
                        )
                    pool = pool_cache[pkey]
                    cache = ContinuationCache()
                    n_unique = unique_path_count(pool)

                    # Score unique geometries once per k (Ak depends on k)
                    unique_by_edges: dict[tuple[str, ...], Any] = {}
                    for cand in pool:
                        unique_by_edges.setdefault(cand.edges, cand)

                    for k in k_vals:
                        scored: dict[str, dict] = {}
                        for edges, cand in unique_by_edges.items():
                            sc = _score_candidate(
                                cand,
                                graph=graph,
                                cost_model=cost_model,
                                energy_params=energy_params,
                                sites=sites,
                                depart_t=float(depart_t),
                                k=k,
                                b=b,
                                usable=usable,
                                pred_mode="causal",
                                snapshot=snapshot,
                                cache=cache,
                                inventory_version=inventory_version,
                            )
                            scored[cand.path_id] = sc
                            candidate_rows.append(
                                {
                                    "od_id": item["od_id"],
                                    "scenario": scenario,
                                    "departure_s": depart_t,
                                    "profile": profile_id,
                                    "k": k,
                                    "path_id": cand.path_id,
                                    "generator": cand.generator,
                                    "n_unique_paths_in_pool": n_unique,
                                    "pred_tt_s": sc["pred_tt_s"],
                                    "pred_energy_kwh": sc["pred_energy_kwh"],
                                    "pred_Qk_percent": sc["pred_Qk_percent"],
                                    "realized_tt_s": sc["realized_tt_s"],
                                    "realized_energy_kwh": sc["realized_energy_kwh"],
                                    "A1_kwh": sc["A1_kwh"],
                                    "A2_kwh": sc["A2_kwh"],
                                    "A2_minus_A1_kwh": sc["A2_minus_A1_kwh"],
                                    "pred_status": sc["pred_status"],
                                    "n_sites_filtered": len(sites),
                                }
                            )

                        # Map generator -> scored (first matching unique)
                        by_gen: dict[str, dict] = {}
                        for cand in pool:
                            if cand.path_id in scored and cand.generator not in by_gen:
                                by_gen[cand.generator] = scored[cand.path_id]

                        def emit_policy(policy: str, sc: dict | None, mode: str, selection_soc: float | None = None):
                            if sc is None or sc["pred_status"] != "ok":
                                outcome_rows.append(
                                    {
                                        "od_id": item["od_id"],
                                        "scenario": scenario,
                                        "departure_s": depart_t,
                                        "profile": profile_id,
                                        "policy": policy,
                                        "k": k,
                                        "selection_soc": selection_soc,
                                        "status": "no_feasible_path",
                                        "n_sites_filtered": len(sites),
                                    }
                                )
                                return
                            qk = sc["pred_Qk"]
                            row = {
                                "od_id": item["od_id"],
                                "scenario": scenario,
                                "departure_s": depart_t,
                                "profile": profile_id,
                                "policy": policy,
                                "k": k,
                                "mode": mode,
                                "selection_soc": selection_soc,
                                "path_id": sc["path_id"],
                                "generator": sc["generator"],
                                "route_edges": " ".join(sc["route_edges"]),
                                "travel_time_s": sc["pred_tt_s"] if mode != "realized" else sc["realized_tt_s"],
                                "predicted_travel_time_s": sc["pred_tt_s"],
                                "realized_travel_time_s": sc["realized_tt_s"],
                                "route_energy_kwh": sc["pred_energy_kwh"],
                                "realized_energy_kwh": sc["realized_energy_kwh"],
                                "A1_kwh": sc["A1_kwh"],
                                "A2_kwh": sc["A2_kwh"],
                                "A2_minus_A1_kwh": sc["A2_minus_A1_kwh"],
                                "Ak_kwh": sc["pred_Ak"],
                                "Qk_soc_fraction": qk,
                                "Qk_soc_percent": sc["pred_Qk_percent"],
                                "realized_Qk_soc_fraction": sc["realized_Qk"],
                                "prefix_ok": sc["pred_prefix_ok"],
                                "realized_prefix_ok": sc["realized_prefix_ok"],
                                "imputed_fraction": sc["pred_imputed_fraction"],
                                "n_sites_filtered": len(sites),
                                "inventory_version": inventory_version,
                                "status": "ok",
                            }
                            for soc in soc_grid:
                                admissible = soc >= qk and sc["pred_prefix_ok"] and sc["pred_Ak"] < float("inf")
                                row[f"admissible_soc_{int(soc*100):02d}"] = bool(admissible)
                                # Realized admissibility at same SOC
                                radm = (
                                    soc >= sc["realized_Qk"]
                                    and sc["realized_prefix_ok"]
                                    and sc["pred_Ak"] < float("inf")
                                )
                                row[f"realized_admissible_soc_{int(soc*100):02d}"] = bool(radm)
                            outcome_rows.append(row)

                        # S / T / E — fixed generators
                        emit_policy("S", by_gen.get("free_flow_fastest"), "free_flow")
                        # Re-score S under free_flow prediction for honesty
                        emit_policy("T", by_gen.get("causal_fastest"), "causal")
                        emit_policy("E", by_gen.get("causal_min_energy"), "causal")

                        # F at each SOC from threshold frontier over unique scored candidates
                        ok_cands = [sc for sc in scored.values() if sc["pred_status"] == "ok" and sc["pred_Ak"] < float("inf")]
                        t_sc = by_gen.get("causal_fastest")
                        t_tt = t_sc["pred_tt_s"] if t_sc and t_sc["pred_status"] == "ok" else float("inf")
                        t_qk_pp = t_sc["pred_Qk_percent"] if t_sc and t_sc["pred_status"] == "ok" else float("inf")

                        for soc in soc_grid:
                            feasible = [
                                sc
                                for sc in ok_cands
                                if sc["pred_Qk"] <= soc + 1e-12 and sc["pred_prefix_ok"]
                            ]
                            if not feasible:
                                emit_policy("F", None, "causal", selection_soc=soc)
                                continue
                            best = min(
                                feasible,
                                key=lambda sc: (sc["pred_tt_s"], sc["path_id"]),
                            )
                            emit_policy("F", best, "causal", selection_soc=soc)

                        # H: hindsight selection using realized Qk at each SOC (diagnostic)
                        for soc in soc_grid:
                            feasible_h = [
                                sc
                                for sc in ok_cands
                                if sc["realized_Qk"] <= soc + 1e-12 and sc["realized_prefix_ok"]
                            ]
                            if not feasible_h:
                                emit_policy("H", None, "realized", selection_soc=soc)
                                continue
                            best_h = min(
                                feasible_h,
                                key=lambda sc: (sc["realized_tt_s"], sc["path_id"]),
                            )
                            emit_policy("H", best_h, "realized", selection_soc=soc)

                        # G6 frontier: min Qk among candidates within +10% of T predicted TT
                        if t_sc and np.isfinite(t_tt) and t_tt > 0:
                            within = [
                                sc
                                for sc in ok_cands
                                if sc["pred_tt_s"] <= t_tt * (1.0 + tt_cap)
                            ]
                            if within:
                                best_q = min(within, key=lambda sc: (sc["pred_Qk"], sc["pred_tt_s"], sc["path_id"]))
                                soc_red = t_qk_pp - best_q["pred_Qk_percent"]
                                frontier_rows.append(
                                    {
                                        "od_id": item["od_id"],
                                        "scenario": scenario,
                                        "departure_s": depart_t,
                                        "profile": profile_id,
                                        "k": k,
                                        "T_path_id": t_sc["path_id"],
                                        "T_Qk_percent": t_qk_pp,
                                        "T_tt_s": t_tt,
                                        "best_path_id": best_q["path_id"],
                                        "best_Qk_percent": best_q["pred_Qk_percent"],
                                        "best_tt_s": best_q["pred_tt_s"],
                                        "soc_reduction_pp": soc_red,
                                        "within_time_cap": True,
                                        "n_candidates_within_cap": len(within),
                                    }
                                )

    pd.DataFrame(outcome_rows).to_csv(out_csv, index=False)
    pd.DataFrame(candidate_rows).to_csv(cand_csv, index=False)
    pd.DataFrame(frontier_rows).to_csv(frontier_csv, index=False)
    summary = {
        "status": "ok",
        "rows": len(outcome_rows),
        "candidate_rows": len(candidate_rows),
        "frontier_rows": len(frontier_rows),
        "ods": len(development_ods),
        "elapsed_s": time.time() - t0,
        "outcomes_csv": str(out_csv),
        "candidate_csv": str(cand_csv),
        "frontier_csv": str(frontier_csv),
        "inventory_version": inventory_version,
        "method_label": cfg.get("routing", {}).get("method_label"),
        "smoke_n": smoke_n,
    }
    atomic_write_json(summary_path, summary)
    return summary
