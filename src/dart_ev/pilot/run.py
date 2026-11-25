"""Execute S/T/E/F/H policy comparisons on frozen sample."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.model import EnergyParams
from dart_ev.energy.validation import load_fitted_params
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import config_path, results_dir
from dart_ev.pilot.feasibility import evaluate_predicted_journey
from dart_ev.pilot.sample import sample_od_pairs
from dart_ev.routing.paths import build_candidate_pool, score_path
from dart_ev.routing.replay import replay_journey
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


def _energy_params(profile_id: str) -> tuple[EnergyParams, float]:
    data = load_profiles()
    usable = float(data["profiles"][profile_id]["usable_capacity_kwh"])
    fitted = load_fitted_params()
    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    if fitted is not None:
        return fitted, usable
    d = data.get("energy_surrogate_defaults", {}).get(profile_id, {})
    alpha = cfg.get("energy", {}).get("alpha_kwh_per_km") or d.get("alpha_kwh_per_km", 0.14)
    p_aux = cfg.get("energy", {}).get("p_aux_kw") or d.get("p_aux_kw", 0.8)
    return EnergyParams(float(alpha), float(p_aux)), usable


def _load_sites() -> list[dict[str, Any]]:
    from dart_ev.paths import datasets_dir

    p = datasets_dir() / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    if not p.is_file():
        p = datasets_dir() / "charging_stations" / "processed" / "sites_primary.csv"
    if not p.is_file():
        return []
    df = pd.read_csv(p)
    # Only primary set with successful snap when column exists
    if "snap_status" in df.columns:
        df = df[df["snap_status"] == "ok"]
    # CSV may coerce numeric OSM/SUMO edge IDs to int; graph keys are strings.
    if "snapped_edge" in df.columns:
        df["snapped_edge"] = df["snapped_edge"].apply(
            lambda x: str(int(x)) if isinstance(x, float) and x == int(x) else str(int(x)) if isinstance(x, (int,)) else (str(x) if pd.notna(x) else None)
        )
    if "edge_id" in df.columns:
        df["edge_id"] = df["edge_id"].astype(str)
    return df.to_dict(orient="records")


def _select_policy_path(
    policy: str,
    pool,
    graph,
    cost_model: EdgeCostModel,
    energy_params: EnergyParams,
    *,
    sites: list[dict],
    depart_t: float,
    k: int,
    b: float,
    usable: float,
    depart_soc: float = 1.0,
):
    if policy == "S":
        cand = next((c for c in pool if c.generator == "free_flow_fastest"), None)
        return (list(cand.edges), "free_flow", cand) if cand else (None, "free_flow", None)
    if policy == "T":
        cand = next((c for c in pool if c.generator == "causal_fastest"), None)
        return (list(cand.edges), "causal", cand) if cand else (None, "causal", None)
    if policy == "E":
        cand = next((c for c in pool if c.generator == "causal_min_energy"), None)
        return (list(cand.edges), "causal", cand) if cand else (None, "causal", None)

    if policy == "H":
        mode = "retrospective"
        best = None
        best_tt = float("inf")
        best_pred = None
        for cand in pool:
            pred = evaluate_predicted_journey(
                graph,
                cost_model,
                energy_params,
                list(cand.edges),
                depart_t,
                sites=sites,
                k=k,
                b_fraction=b,
                usable_capacity_kwh=usable,
                mode=mode,
                depart_soc_fraction=depart_soc,
            )
            if not pred.feasible:
                continue
            if pred.predicted_travel_time_s < best_tt or (
                pred.predicted_travel_time_s == best_tt
                and (best is None or cand.path_id < best.path_id)
            ):
                best_tt = pred.predicted_travel_time_s
                best = cand
                best_pred = pred
        if best is None:
            return None, mode, None
        return list(best.edges), mode, best

    # F — min predicted time among causally predicted feasible paths (hindsight excluded)
    mode = "causal"
    best = None
    best_tt = float("inf")
    for cand in pool:
        pred = evaluate_predicted_journey(
            graph,
            cost_model,
            energy_params,
            list(cand.edges),
            depart_t,
            sites=sites,
            k=k,
            b_fraction=b,
            usable_capacity_kwh=usable,
            mode=mode,
            depart_soc_fraction=depart_soc,
        )
        if not pred.feasible:
            continue
        if pred.predicted_travel_time_s < best_tt or (
            pred.predicted_travel_time_s == best_tt and (best is None or cand.path_id < best.path_id)
        ):
            best_tt = pred.predicted_travel_time_s
            best = cand
    if best is None:
        return None, mode, None
    return list(best.edges), mode, best


def _witness_record(
    item: dict,
    scenario: str,
    depart_t: float,
    profile: str,
    policy: str,
    k: int,
    route: list[str],
    replay,
    cand,
) -> dict[str, Any]:
    best_site = None
    if replay.site_records:
        finite = [s for s in replay.site_records if s.get("continuation_energy_kwh", float("inf")) < float("inf")]
        if finite:
            best_site = min(finite, key=lambda s: s.get("continuation_energy_kwh", float("inf")))
    return {
        "od_id": item.get("od_id"),
        "scenario": scenario,
        "departure_s": depart_t,
        "profile": profile,
        "policy": policy,
        "k": k,
        "path_id": cand.path_id if cand else hash_edge_sequence(route),
        "generator": cand.generator if cand else None,
        "route_edges": route,
        "continuation_witness": list((best_site or {}).get("continuation_edges") or []),
        "continuation_site_id": (best_site or {}).get("site_id"),
        "A1_kwh": (
            min(
                (s.get("continuation_energy_kwh", float("inf")) for s in replay.site_records),
                default=float("inf"),
            )
            if replay.site_records
            else float("inf")
        ),
        "Ak_kwh": replay.Ak_kwh,
        "Rk_kwh": replay.Rk_kwh,
        "Qk_soc_fraction": replay.Qk_soc_fraction,
    }


def run_pilot(force: bool = False) -> dict[str, Any]:
    out_csv = results_dir() / "pilot_outcomes.csv"
    out_json = results_dir() / "pilot_outcomes_summary.json"
    witness_path = results_dir() / "pilot_witnesses.jsonl"
    if out_csv.is_file() and not force:
        return json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else {"status": "cached"}

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    sample = sample_od_pairs(force=False)
    graph = get_cached_graph()
    sites = _load_sites()
    profiles = [
        cfg.get("vehicles", {}).get("primary_profile", "dacia_spring_representative"),
        cfg.get("vehicles", {}).get("secondary_profile", "megane_etech_representative"),
    ]
    scenarios = cfg.get("scenarios", {}).get("development", [])
    departures = cfg.get("departures_seconds", [900, 1500, 2100])
    k_vals = cfg.get("redundancy_k", [1, 2])
    b = float(cfg.get("safety_margin", {}).get("primary_b_fraction", 0.05))
    cap = int(cfg.get("routing", {}).get("candidate_cap", 6))
    policies = cfg.get("pilot_policies", ["S", "T", "E", "F", "H"])
    wt = float(cfg.get("routing", {}).get("weighted_time_energy", {}).get("w_time", 0.7))
    we = float(cfg.get("routing", {}).get("weighted_time_energy", {}).get("w_energy", 0.3))
    soc_grid = [float(x) / 100.0 for x in cfg.get("soc_grid_percent", [])]
    selection_soc = 1.0

    rows: list[dict[str, Any]] = []
    witnesses: list[dict[str, Any]] = []
    development_ods = [d for d in sample.get("development", []) if not d.get("holdout")]
    development_ods = sorted(development_ods, key=lambda x: str(x.get("od_id")))
    # Predeclared computational bound (PILOT_PROTOCOL amendment 2026-11-25T20:10:00Z):
    # primary profile only for Stage 1 gates.
    primary_profile = cfg.get("vehicles", {}).get("primary_profile", "dacia_spring_representative")
    from dart_ev.routing.reserve import clear_continuation_cache

    for scenario in scenarios:
        logger.info("Loading sparse cost bins for scenario %s", scenario)
        clear_continuation_cache()
        bins = load_scenario_cost_bins(scenario)
        cost_model = EdgeCostModel(graph, scenario_bins=bins)
        freeflow_model = EdgeCostModel(graph, scenario_bins={})
        pool_cache: dict[tuple[str, str, int], Any] = {}

        for oi, item in enumerate(development_ods):
            if oi % 5 == 0:
                logger.info("scenario=%s od_progress=%d/%d rows=%d", scenario, oi, len(development_ods), len(rows))
            o, d = item["origin_edge"], item["dest_edge"]
            for depart_t in departures:
                profile_id = primary_profile
                energy_params, usable = _energy_params(profile_id)
                pkey = (o, d, int(depart_t))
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
                    )
                pool = pool_cache[pkey]
                ff_route, _, ff_cand = _select_policy_path(
                    "S", pool, graph, cost_model, energy_params,
                    sites=sites, depart_t=float(depart_t), k=1, b=b, usable=usable,
                )
                ff_tt = None
                if ff_route:
                    trav_ff, _ = score_path(ff_route, float(depart_t), freeflow_model, energy_params, mode="free_flow")
                    ff_tt = trav_ff.total_time_s if trav_ff.status == "ok" else None

                if not pool:
                    rows.append(
                        {
                            "od_id": item["od_id"],
                            "scenario": scenario,
                            "departure_s": depart_t,
                            "profile": profile_id,
                            "policy": None,
                            "status": "no_candidate_pool",
                        }
                    )
                    continue

                for policy in policies:
                    # F/H selection depends on k; S/T/E routes do not.
                    routes_by_k: dict[int, tuple] = {}
                    for k in k_vals:
                        if policy in {"S", "T", "E"} and 1 in routes_by_k:
                            routes_by_k[k] = routes_by_k[1]
                            continue
                        routes_by_k[k] = _select_policy_path(
                            policy,
                            pool,
                            graph,
                            cost_model,
                            energy_params,
                            sites=sites,
                            depart_t=float(depart_t),
                            k=k,
                            b=b,
                            usable=usable,
                            depart_soc=selection_soc,
                        )

                    # Replay once per unique route; derive k-specific Q from same site records.
                    replay_by_route: dict[tuple[str, ...], Any] = {}
                    for k in k_vals:
                        route, mode, cand = routes_by_k[k]
                        if not route:
                            rows.append(
                                {
                                    "od_id": item["od_id"],
                                    "scenario": scenario,
                                    "departure_s": depart_t,
                                    "profile": profile_id,
                                    "policy": policy,
                                    "k": k,
                                    "status": "no_feasible_path",
                                }
                            )
                            continue
                        key = tuple(route)
                        if key not in replay_by_route:
                            # Use max k for site listing once; recompute Ak/Rk/Qk per k below.
                            replay_by_route[key] = (
                                replay_journey(
                                    graph,
                                    cost_model,
                                    energy_params,
                                    route,
                                    float(depart_t),
                                    sites=sites,
                                    k=max(k_vals),
                                    b_fraction=b,
                                    usable_capacity_kwh=usable,
                                    mode=mode,
                                ),
                                mode,
                                cand,
                            )
                        base_replay, mode, cand = replay_by_route[key]
                        from dart_ev.routing.reserve import compute_Ak, compute_Qk, compute_Rk

                        energies = [
                            s.get("continuation_energy_kwh", float("inf"))
                            for s in base_replay.site_records
                        ]
                        finite_sites = sorted(x for x in energies if x is not None and x < float("inf"))
                        a1 = finite_sites[0] if len(finite_sites) >= 1 else float("inf")
                        a2 = finite_sites[1] if len(finite_sites) >= 2 else float("inf")
                        ak = compute_Ak(energies, k)
                        rk = compute_Rk(ak, b, usable)
                        qk = compute_Qk(base_replay.route_energy_kwh, rk, usable)

                        row: dict[str, Any] = {
                            "od_id": item["od_id"],
                            "scenario": scenario,
                            "departure_s": depart_t,
                            "profile": profile_id,
                            "policy": policy,
                            "k": k,
                            "mode": mode,
                            "path_id": cand.path_id if cand else hash_edge_sequence(route),
                            "route_edges": " ".join(route),
                            "travel_time_s": base_replay.arrival_t - float(depart_t),
                            "free_flow_baseline_tt_s": ff_tt,
                            "route_energy_kwh": base_replay.route_energy_kwh,
                            "A1_kwh": a1,
                            "A2_kwh": a2,
                            "A2_minus_A1_kwh": (a2 - a1) if len(finite_sites) >= 2 else float("nan"),
                            "Ak_kwh": ak,
                            "Rk_kwh": rk,
                            "Qk_soc_fraction": qk,
                            "Qk_soc_percent": qk * 100 if qk < float("inf") else float("inf"),
                            "prefix_ok": base_replay.prefix_ok,
                            "legal": base_replay.legal,
                            "imputed_fraction_flag": "high_imputation" in base_replay.reasons,
                            "status": base_replay.traversal_status,
                        }
                        for soc in soc_grid:
                            admissible = soc >= qk and base_replay.prefix_ok and ak < float("inf")
                            row[f"admissible_soc_{int(soc*100):02d}"] = bool(admissible)
                        rows.append(row)
                        witnesses.append(
                            _witness_record(item, scenario, depart_t, profile_id, policy, k, route, base_replay, cand)
                        )

    df = pd.DataFrame(rows)
    results_dir().mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)
    with witness_path.open("w", encoding="utf-8") as fh:
        for w in witnesses:
            fh.write(json.dumps(w, default=str) + "\n")

    summary = {
        "status": "ok",
        "rows": len(rows),
        "ods": len(development_ods),
        "witnesses": len(witnesses),
        "outcomes_csv": str(out_csv),
        "witnesses_jsonl": str(witness_path),
        "policies": policies,
        "fifo_limitation": "time-dependent edge costs may violate FIFO; pilot uses frozen path + sequential replay",
    }
    atomic_write_json(out_json, summary)
    return summary