"""Stage 5 measurement campaign: plan routes, score estimators, run probes."""
from __future__ import annotations

import json
import logging
import math
import time
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import yaml

from dart_ev.accessibility.policies import policy_B1, policy_B2, policy_B3
from dart_ev.accessibility.rcsp import PathResult, energy_constrained_shortest_path, order_statistic_Tk
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_battery_totals, parse_tripinfo_rows
from dart_ev.energy.model import EnergyParams
from dart_ev.energy.probes import _run_scenario_with_probes, _write_probe_routes
from dart_ev.network.graph import get_cached_graph, load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.stage5.assignment_map import (
    audit_cardinality,
    build_assignment_table,
    dedupe_executions,
    join_outcomes_to_roles,
)
from dart_ev.stage5.cost_bins import background_paths, load_stage5_cost_model
from dart_ev.stage5.endpoints import sumo_route_edges
from dart_ev.stage5.estimators import EstimatorId, F5Field, estimate_path
from dart_ev.stage5.horizon import load_stage5_config
from dart_ev.stage5.teleport_audit import audit_tripinfo_row
from dart_ev.stage5.vehroute_parse import BackgroundTraversalIndex
from dart_ev.traffic.costs import EdgeCostModel
from dart_ev.traffic.simulate import _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence, sha256_file

logger = logging.getLogger(__name__)

PHASE_PLANNED = {
    "calibration": "planned_cases_calibration.csv",
    "primary_test": "planned_cases_primary.csv",
    "spatial_test": "planned_cases_spatial.csv",
}


def _phase_dir(phase: str, *, smoke: bool = False) -> Path:
    d = project_root() / "results" / "stage5" / phase
    if smoke:
        d = d / "smoke"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _f6_calibrated() -> bool:
    """True once F6 parameters are locked (calibrated or explicit default fallback)."""
    p = project_root() / "results" / "stage5" / "calibration" / "f6_locked.json"
    if not p.is_file():
        return False
    doc = json.loads(p.read_text(encoding="utf-8"))
    if doc.get("status") == "blocked":
        return False
    # Locked calibrated params OR explicit default fallback after failed integrity.
    return ("lambda_veh_s" in doc and "theta_s" in doc) and doc.get("status") in {
        "ok",
        "default_fallback",
    }


def _checkpoint(phase: str, seed: int, scenario: str, *, smoke: bool) -> Path:
    d = _phase_dir(phase, smoke=smoke) / "checkpoints"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"seed_{seed}_{scenario}.json"


def _background_ready(phase: str, seed: int, scenario: str) -> bool:
    bp = background_paths(phase, seed, scenario)
    if not bp["edgedata"].is_file():
        return False
    if bp["run_summary"].is_file():
        try:
            meta = json.loads(bp["run_summary"].read_text(encoding="utf-8"))
            return bool(meta.get("edgedata_ok", True))
        except json.JSONDecodeError:
            pass
    return bp["edgedata"].stat().st_size > 0


def _site_edge(sites: list[dict], sid: str | None) -> str:
    if not sid:
        return ""
    for s in sites:
        if str(s.get("canonical_id")) == sid:
            return str(s.get("snapped_edge") or "")
    return ""


def _energy_of_factory(graph, alpha: float, p_aux: float, time_of: Callable[[str], float]):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        meta = graph.edges[eid]
        return ep.edge_energy_kwh(meta.length_m, time_of(eid))

    return energy_of


def _policy_bh(
    graph,
    dest_edge: str,
    sites: list[dict],
    *,
    time_of: Callable[[str], float],
    energy_of: Callable[[str], float],
    budget_kwh: float,
    k: int,
    deadline_s: float,
    label_cap: int,
):
    """Historical-only site/route selection under F5 (same solver as B3, different field)."""
    from dart_ev.accessibility.policies import evaluate_sites, _rank_feasible, verify_T2_identity

    res = evaluate_sites(
        graph, dest_edge, sites, time_of=time_of, energy_of=energy_of, budget_kwh=budget_kwh, label_cap=label_cap
    )
    ranked = _rank_feasible(res)
    times = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in res.items()}
    Tk = order_statistic_Tk(times, k)
    N = sum(1 for t in times.values() if math.isfinite(t) and t <= deadline_s)
    from dart_ev.accessibility.policies import PolicyChoice

    if not ranked:
        return PolicyChoice("BH", None, PathResult((), float("inf"), float("inf"), "infeasible"), float("inf"), T_k_s=Tk, N_at_deadline=N), res
    sid, path = ranked[0]
    sec = ranked[1] if k >= 2 and len(ranked) > 1 else None
    return (
        PolicyChoice(
            "BH",
            sid,
            path,
            path.time_s,
            secondary_site_id=sec[0] if sec else None,
            secondary_path=sec[1] if sec else None,
            T_k_s=Tk,
            N_at_deadline=N,
            notes=f"T2_identity_ok={verify_T2_identity(times)};field=F5",
        ),
        res,
    )


def _append_path_rows(
    path_rows: list[dict],
    *,
    case: dict,
    policy: str,
    choice,
    sites: list[dict],
    k: int = 2,
) -> None:
    roles = [("primary", choice.site_id, choice.path)]
    if k >= 2 and choice.secondary_site_id and choice.secondary_path is not None:
        roles.append(("secondary", choice.secondary_site_id, choice.secondary_path))
    for role, sid, path in roles:
        edges = list(path.edges) if path is not None else []
        se = _site_edge(sites, sid)
        path_rows.append(
            {
                **case,
                "policy": policy,
                "k": k,
                "role": role,
                "site_id": sid,
                "site_edge": se,
                "arrival_edge": se,
                "origin_edge": case["dest_edge"],
                "edges": " ".join(edges),
                "n_edges": len(edges),
                "path_hash": hash_edge_sequence(edges) if edges else "",
                "pred_time_s": path.time_s if path is not None else float("nan"),
                "pred_energy_kwh": path.energy_kwh if path is not None else float("nan"),
                "path_status": path.status if path is not None else "missing",
                "T_k_s": choice.T_k_s,
            }
        )


def plan_routes(
    phase: str,
    *,
    force: bool = False,
    include_br: bool = False,
    smoke_n: int | None = None,
    smoke: bool = False,
) -> dict[str, Any]:
    cfg = load_stage5_config()
    root = project_root()
    if smoke_n is not None:
        smoke = True
    out = _phase_dir(phase, smoke=smoke)
    paths_csv = out / "paths.csv"
    cases_csv = out / "cases.csv"
    summary_json = out / "plan_summary.json"
    if paths_csv.is_file() and summary_json.is_file() and not force:
        return json.loads(summary_json.read_text(encoding="utf-8"))

    planned = pd.read_csv(root / "results" / "stage5" / PHASE_PLANNED[phase])
    if smoke_n is not None:
        planned = planned.head(int(smoke_n))
    if include_br and phase == "primary_test" and _f6_calibrated():
        br = pd.read_csv(root / "results" / "stage5" / "planned_cases_br_subset.csv")
        br["br_flag"] = True
        planned = planned.copy()
        planned["br_flag"] = False
        # BR uses same cases; mark which get BR
        br_keys = set(zip(br["seed"], br["scenario"], br["departure_s"], br["dest_edge"].astype(str)))
        planned["br_flag"] = [
            (int(r.seed), r.scenario, int(r.departure_s), str(r.dest_edge)) in br_keys for r in planned.itertuples()
        ]

    f5_path = root / "results" / "stage5" / "training" / "f5_field" / "f5_field.json"
    if not f5_path.is_file():
        return {"status": "blocked", "reason": "missing_f5_field"}
    f5 = F5Field.load(f5_path)

    f6_locked = root / "results" / "stage5" / "calibration" / "f6_locked.json"
    f6_params = None
    if f6_locked.is_file():
        f6_params = json.loads(f6_locked.read_text(encoding="utf-8"))

    graph = get_cached_graph()
    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"], conservative=True, inventory_version=cfg["inventory"]["version"]
    )
    alpha = float(cfg["energy"]["alpha_kwh_per_km"])
    p_aux = float(cfg["energy"]["p_aux_kw"])
    usable = float(cfg["vehicle"]["usable_capacity_kwh"])
    soc = float(cfg["vehicle"]["continuation_soc"])
    margin = float(cfg["vehicle"]["safety_margin"])
    B = usable * max(0.0, soc - margin)
    age = float(cfg["traffic"]["causal_max_observation_age_s"])
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    label_cap = 500_000
    bin_s = int(cfg["simulation"]["bin_seconds"])
    horizon = float(cfg["simulation"]["total_horizon_s"])

    path_rows: list[dict[str, Any]] = []
    case_rows: list[dict[str, Any]] = []
    t0 = time.time()

    skipped: list[str] = []
    for (seed, scenario), g in planned.groupby(["seed", "scenario"]):
        seed = int(seed)
        bg_phase = phase if phase in ("calibration", "primary_test", "spatial_test") else "calibration"
        ck = _checkpoint(phase, seed, scenario, smoke=smoke)
        if ck.is_file() and not force:
            prev = json.loads(ck.read_text(encoding="utf-8"))
            if prev.get("status") == "ok" and (out / f"paths_seed_{seed}_{scenario}.csv").is_file():
                path_rows.extend(pd.read_csv(out / f"paths_seed_{seed}_{scenario}.csv").to_dict("records"))
                case_rows.extend(pd.read_csv(out / f"cases_seed_{seed}_{scenario}.csv").to_dict("records"))
                continue
        if not _background_ready(bg_phase, seed, scenario):
            skipped.append(f"{seed}:{scenario}")
            atomic_write_json(ck, {"status": "blocked", "reason": "background_not_ready", "seed": seed, "scenario": scenario})
            continue
        logger.info("plan phase=%s seed=%s scenario=%s n=%d", phase, seed, scenario, len(g))
        cost = load_stage5_cost_model(graph, bg_phase, seed, scenario, cfg=cfg)

        bp = background_paths(bg_phase, seed, scenario)
        trav_idx = BackgroundTraversalIndex.from_vehroute(bp["vehroute"]) if bp["vehroute"].is_file() else None

        for _, crow in g.iterrows():
            dest = str(crow["dest_edge"])
            dep = float(crow["departure_s"])
            case = {
                "phase": phase,
                "case_id": crow["case_id"],
                "seed": seed,
                "scenario": scenario,
                "departure_s": int(dep),
                "dest_edge": dest,
                "profile": cfg["vehicle"]["primary_profile"],
            }
            snap = cost.build_snapshot(dep, max_age_s=age)

            def time_causal(eid, _snap=snap):
                tt, _, _ = _snap.travel_time(eid, graph.edges[eid].free_flow_time_s)
                return tt

            def time_ff(eid):
                return graph.edges[eid].free_flow_time_s

            def time_f5(eid, _reg=scenario, _t=dep):
                tt, _, _, _ = f5.lookup(_reg, eid, _t, graph.edges[eid].free_flow_time_s)
                return tt

            e_ff = _energy_of_factory(graph, alpha, p_aux, time_ff)
            e_c = _energy_of_factory(graph, alpha, p_aux, time_causal)
            e_f5 = _energy_of_factory(graph, alpha, p_aux, time_f5)

            b1, b1_res = policy_B1(graph, dest, sites, energy_of=e_ff, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap)
            b2 = policy_B2(graph, dest, sites, b1_paths=b1_res, time_of=time_causal, energy_of=e_c, budget_kwh=B, k=2, deadline_s=deadline)
            b3, _ = policy_B3(graph, dest, sites, time_of=time_causal, energy_of=e_c, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap)
            bh, _ = _policy_bh(graph, dest, sites, time_of=time_f5, energy_of=e_f5, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap)

            for pol, choice in (("B1", b1), ("B2", b2), ("B3", b3), ("BH", bh)):
                _append_path_rows(path_rows, case=case, policy=pol, choice=choice, sites=sites, k=2)

            # BR after F6 locked
            if include_br and f6_params and bool(crow.get("br_flag", False)):
                lam = float(f6_params.get("lambda_veh_s", 50))
                th = float(f6_params.get("theta_s", 180))

                def time_f6(eid, _reg=scenario, _t=dep, _lam=lam, _th=th, _cost=cost, _bg=trav_idx):
                    pe = estimate_path(
                        EstimatorId.F6,
                        graph=graph,
                        cost=_cost,
                        edges=[eid],
                        t0=_t,
                        regime=_reg,
                        origin_edge=None,
                        background=_bg,
                        f5_field=f5,
                        cfg=cfg,
                        f6_lambda=_lam,
                        f6_theta=_th,
                    )
                    return pe.total_time_s if math.isfinite(pe.total_time_s) else time_f5(eid)

                e_f6 = _energy_of_factory(graph, alpha, p_aux, time_f6)
                br_choice, _ = _policy_bh(
                    graph, dest, sites, time_of=time_f6, energy_of=e_f6, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                )
                br_choice.policy = "BR"
                _append_path_rows(path_rows, case=case, policy="BR", choice=br_choice, sites=sites, k=2)

            case_rows.append(
                {
                    **case,
                    "B1_Tk_s": b1.T_k_s,
                    "B2_Tk_s": b2.T_k_s,
                    "B3_Tk_s": b3.T_k_s,
                    "BH_Tk_s": bh.T_k_s,
                    "B1_site": b1.site_id,
                    "B3_site": b3.site_id,
                    "BH_site": bh.site_id,
                }
            )

        chunk_paths = [r for r in path_rows if r.get("seed") == seed and r.get("scenario") == scenario]
        if chunk_paths:
            pd.DataFrame(chunk_paths).to_csv(out / f"paths_seed_{seed}_{scenario}.csv", index=False)
        chunk_cases = [r for r in case_rows if r.get("seed") == seed and r.get("scenario") == scenario]
        if chunk_cases:
            pd.DataFrame(chunk_cases).to_csv(out / f"cases_seed_{seed}_{scenario}.csv", index=False)
        atomic_write_json(
            ck,
            {"status": "ok", "seed": seed, "scenario": scenario, "n_cases": len(g), "smoke": smoke},
        )

    pdf = pd.DataFrame(path_rows)
    cdf = pd.DataFrame(case_rows)
    pdf.to_csv(paths_csv, index=False)
    cdf.to_csv(cases_csv, index=False)

    # Score estimators on unique routes and freeze predictions before probes
    pred_dir = out / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)
    score_rows = _score_estimators(pdf, phase, cfg, f5, f6_params)
    pred_csv = pred_dir / "estimator_predictions.csv"
    pd.DataFrame(score_rows).to_csv(pred_csv, index=False)
    pred_hash = sha256_file(pred_csv)
    atomic_write_json(
        pred_dir / "predictions_manifest.json",
        {
            "phase": phase,
            "n_prediction_rows": len(score_rows),
            "sha256": pred_hash,
            "frozen_before_probes": True,
            "elapsed_s": time.time() - t0,
        },
    )

    assign = build_assignment_table(
        pdf.to_dict(orient="records"),
        experiment_version="stage5-v2",
        default_profile=cfg["vehicle"]["primary_profile"],
    )
    uniq, assign2 = dedupe_executions(assign)
    card = audit_cardinality(assign2)
    assign2.to_csv(out / "role_assignments_planned.csv", index=False)
    uniq.to_csv(out / "unique_executions_planned.csv", index=False)
    atomic_write_json(out / "assignment_cardinality.json", card)

    summary = {
        "status": "ok",
        "phase": phase,
        "n_cases": len(cdf),
        "n_path_roles": len(pdf),
        "n_unique_executions": int(card.get("n_unique_executions", len(uniq))),
        "predictions_sha256": pred_hash,
        "elapsed_s": time.time() - t0,
        "include_br": include_br and f6_params is not None,
        "skipped_background_chunks": skipped,
        "smoke": smoke,
    }
    atomic_write_json(summary_json, summary)
    return summary


def _score_estimators(
    pdf: pd.DataFrame,
    phase: str,
    cfg: dict[str, Any],
    f5: F5Field,
    f6_params: dict | None,
) -> list[dict[str, Any]]:
    graph = get_cached_graph()
    age = float(cfg["traffic"]["causal_max_observation_age_s"])
    bin_s = int(cfg["simulation"]["bin_seconds"])
    horizon = float(cfg["simulation"]["total_horizon_s"])
    bg_phase = "calibration" if phase == "calibration" else phase
    lam = float((f6_params or {}).get("lambda_veh_s", cfg["estimators"]["F6_default_lambda_veh_s"]))
    th = float((f6_params or {}).get("theta_s", cfg["estimators"]["F6_default_theta_s"]))

    cache_cost: dict[tuple, EdgeCostModel] = {}
    cache_trav: dict[tuple, Any] = {}
    rows: list[dict[str, Any]] = []
    seen: set[tuple] = set()

    for _, r in pdf.iterrows():
        edges = str(r["edges"]).split() if pd.notna(r["edges"]) and str(r["edges"]).strip() else []
        key = (int(r["seed"]), r["scenario"], int(r["departure_s"]), r["path_hash"], r["origin_edge"], r.get("arrival_edge"))
        if key in seen or not edges:
            continue
        seen.add(key)
        seed = int(r["seed"])
        sc = r["scenario"]
        ck = (seed, sc)
        if ck not in cache_cost:
            cache_cost[ck] = load_stage5_cost_model(graph, bg_phase, seed, sc, cfg=cfg)
            bp = background_paths(bg_phase, seed, sc)
            cache_trav[ck] = (
                BackgroundTraversalIndex.from_vehroute(bp["vehroute"]) if bp["vehroute"].is_file() else None
            )
        cost = cache_cost[ck]
        trav = cache_trav[ck]
        dep = float(r["departure_s"])
        origin = str(r["origin_edge"])
        for est in (
            EstimatorId.F0,
            EstimatorId.F1,
            EstimatorId.F2,
            EstimatorId.F3,
            EstimatorId.F4,
            EstimatorId.F5,
            EstimatorId.F6,
            EstimatorId.F6_SUPPORT_ONLY,
            EstimatorId.F6_AGE_ONLY,
            EstimatorId.F5_ONLY,
        ):
            pe = estimate_path(
                est,
                graph=graph,
                cost=cost,
                edges=edges,
                t0=dep,
                regime=sc,
                origin_edge=origin,
                background=trav,
                f5_field=f5,
                cfg=cfg,
                f6_lambda=lam,
                f6_theta=th,
            )
            rows.append(
                {
                    "phase": phase,
                    "seed": seed,
                    "scenario": sc,
                    "departure_s": int(dep),
                    "dest_edge": r["dest_edge"],
                    "policy": r["policy"],
                    "role": r["role"],
                    "site_id": r["site_id"],
                    "path_hash": r["path_hash"],
                    "estimator": est.value if hasattr(est, "value") else str(est),
                    "pred_time_s": pe.total_time_s,
                    "status": pe.status,
                    "imputed_fraction": pe.imputed_fraction,
                }
            )
    return rows


def run_probes(phase: str, *, force: bool = False, chunk_size: int = 6, smoke: bool = False) -> dict[str, Any]:
    if phase in ("primary_test", "spatial_test") and not _f6_calibrated():
        return {
            "status": "blocked",
            "reason": "F6 not locked/calibrated; test probe outcomes forbidden until calibration completes",
            "phase": phase,
        }
    cfg = load_stage5_config()
    out = _phase_dir(phase, smoke=smoke)
    paths_csv = out / "paths.csv"
    if not paths_csv.is_file():
        return {"status": "blocked", "reason": "missing_paths", "hint": "run plan-routes first"}
    summary_path = out / "probe_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    pred_manifest = out / "predictions" / "predictions_manifest.json"
    if not pred_manifest.is_file():
        return {"status": "blocked", "reason": "predictions_not_frozen"}

    pdf = pd.read_csv(paths_csv)
    assign = build_assignment_table(
        pdf.to_dict(orient="records"),
        experiment_version="stage5-v2",
        default_profile=cfg["vehicle"]["primary_profile"],
    )
    uniq, assign = dedupe_executions(assign)
    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO missing"}

    profiles_doc = load_profiles()
    net_path = load_net_path()
    scen_dir = _scenario_dir()
    end_s = int(cfg["simulation"]["total_horizon_s"])
    probe_out = out / "probes"
    probe_out.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict[str, Any]] = []
    for (seed, scenario), g in uniq.groupby(["seed", "scenario"]):
        seed = int(seed)
        ck = out / "checkpoints" / f"probes_seed_{seed}_{scenario}.json"
        if ck.is_file() and not force:
            prev = json.loads(ck.read_text(encoding="utf-8"))
            if prev.get("status") == "ok" and (out / "probes" / f"seed_{seed}" / scenario / "chunk_results.csv").is_file():
                all_rows.extend(pd.read_csv(out / "probes" / f"seed_{seed}" / scenario / "chunk_results.csv").to_dict("records"))
                continue
        trips = []
        for _, r in g.iterrows():
            edges_cont = str(r.get("edges", "")).split() if pd.notna(r.get("edges")) else []
            origin = str(r["origin_edge"])
            route = sumo_route_edges(origin, edges_cont)
            if not route:
                continue
            ph = str(r.get("path_hash") or "nop")[:10]
            pid = f"s{seed}_{scenario}_{ph}_{int(r['requested_dep_s'])}".replace("-", "m")[:80]
            trips.append(
                {
                    "probe_id": pid,
                    "scenario": scenario,
                    "departure_s": int(r["requested_dep_s"]),
                    "profile": cfg["vehicle"]["primary_profile"],
                    "origin_edge": origin,
                    "dest_edge": str(r.get("arrival_edge") or ""),
                    "edges": route,
                    "execution_key": r["execution_key"],
                    "path_hash": r["path_hash"],
                    "seed": seed,
                }
            )
        scen_out = probe_out / f"seed_{seed}" / scenario
        scen_out.mkdir(parents=True, exist_ok=True)
        rou_src = scen_dir.parent / "routes" / f"{scenario}.rou.xml"
        for i in range(0, len(trips), chunk_size):
            chunk = trips[i : i + chunk_size]
            probe_rou = scen_out / f"probes_{i}.rou.xml"
            _write_probe_routes(probe_rou, chunk, profiles_doc)
            proc = _run_scenario_with_probes(
                scenario,
                probe_rou,
                scen_out,
                rou_src,
                net_path,
                begin=0,
                end=end_s,
            )
            # pass seed to SUMO via re-run if needed — probe interference background uses default seed;
            # primary outcome uses request-to-arrival against this background
            tip = scen_out / f"probe_{scenario}_tripinfo.xml"
            bat = scen_out / f"probe_{scenario}_battery.xml"
            tip_c = scen_out / f"probe_{scenario}_tripinfo_{i}.xml"
            bat_c = scen_out / f"probe_{scenario}_battery_{i}.xml"
            if tip.is_file():
                tip.replace(tip_c)
            if bat.is_file():
                bat.replace(bat_c)
            trip_rows = parse_tripinfo_rows(tip_c) if tip_c.is_file() else []
            batt = parse_battery_totals(bat_c) if bat_c.is_file() else {}
            by_id = {tr["id"]: tr for tr in trip_rows}
            for trip in chunk:
                vid = trip["probe_id"]
                tr = by_id.get(vid, {})
                # SUMO 1.28 tripinfo lacks teleported=; vaporized marks removal/teleport.
                attrs = {k: str(v) for k, v in tr.items() if v is not None}
                vap = attrs.get("vaporized", "")
                tele = audit_tripinfo_row(attrs, is_probe=True)
                teleported = None if tele.teleport_count is None else tele.teleport_count > 0
                if vap not in ("", "None", "nan"):
                    teleported = True
                # Missing teleport attr is inconclusive; completed non-vaporized trips remain
                # valid when no positive teleport evidence (do not fabricate zero counts).
                invalid = bool(teleported)
                dur = tr.get("duration")
                dep_act = tr.get("depart")
                arr = tr.get("arrival")
                delay = None
                if dep_act is not None:
                    delay = float(dep_act) - float(trip["departure_s"])
                req_arr = None
                if arr is not None:
                    req_arr = float(arr) - float(trip["departure_s"])
                all_rows.append(
                    {
                        "phase": phase,
                        "probe_id": vid,
                        "seed": seed,
                        "scenario": scenario,
                        "requested_dep_s": trip["departure_s"],
                        "execution_key": trip["execution_key"],
                        "path_hash": trip["path_hash"],
                        "origin_edge": trip["origin_edge"],
                        "duration_s": dur,
                        "depart_actual": dep_act,
                        "arrival_actual": arr,
                        "insertion_delay_s": delay,
                        "request_to_arrival_s": req_arr,
                        "teleported": teleported,
                        "teleport_invalid": invalid,
                        "teleport_reason": tele.invalid_reason,
                        "probe_energy_kwh": batt.get(vid, tr.get("probe_energy_kwh")),
                        "route_length_m": tr.get("routeLength"),
                        "completed": vid in by_id and dur is not None and not invalid,
                        "returncode": proc.returncode,
                        "chunk": i,
                    }
                )
        if all_rows:
            pd.DataFrame([r for r in all_rows if r.get("seed") == seed and r.get("scenario") == scenario]).to_csv(
                scen_out / "chunk_results.csv", index=False
            )
        atomic_write_json(ck, {"status": "ok", "seed": seed, "scenario": scenario, "n_probes": len(trips)})

    rdf = pd.DataFrame(all_rows)
    rdf.to_csv(out / "probe_results.csv", index=False)
    if phase == "calibration" and not rdf.empty:
        cal_root = project_root() / "results" / "stage5" / "calibration"
        cal_root.mkdir(parents=True, exist_ok=True)
        labels = rdf[rdf["completed"] == True].copy()  # noqa: E712
        labels.to_csv(cal_root / "calibration_labels.csv", index=False)
    joined = join_outcomes_to_roles(assign, rdf)
    joined.to_csv(out / "role_outcomes.csv", index=False)

    contrasts = _policy_contrasts(joined, cfg)
    contrasts.to_csv(out / "policy_contrasts.csv", index=False)

    n_planned = len(assign)
    n_complete = int(joined["completed"].fillna(False).sum()) if "completed" in joined.columns else 0
    summary = {
        "status": "ok",
        "phase": phase,
        "n_unique_probes": len(rdf),
        "n_role_assignments": n_planned,
        "n_role_completed": n_complete,
        "completion_fraction_roles": n_complete / n_planned if n_planned else 0.0,
        "predictions_sha256": json.loads(pred_manifest.read_text(encoding="utf-8")).get("sha256"),
    }
    atomic_write_json(summary_path, summary)
    return summary


def _policy_contrasts(joined: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """k=2 fixed-pair max of request-to-arrival and duration per policy."""
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    rows = []
    if joined.empty:
        return pd.DataFrame()
    keys = ["phase", "seed", "scenario", "requested_dep_s", "dest_edge"]
    for cols in keys:
        if cols not in joined.columns:
            if cols == "dest_edge" and "case_id" in joined.columns:
                joined = joined.copy()
                joined["dest_edge"] = joined["case_id"].astype(str).str.split("|").str[-1]
            elif cols == "requested_dep_s" and "departure_s" in joined.columns:
                joined = joined.copy()
                joined["requested_dep_s"] = joined["departure_s"]
    for (phase, seed, sc, dep, dest), g in joined.groupby(["phase", "seed", "scenario", "requested_dep_s", "dest_edge"], dropna=False):
        rec = {"phase": phase, "seed": seed, "scenario": sc, "departure_s": dep, "dest_edge": dest}
        for pol in sorted(g["policy"].dropna().unique()):
            sub = g[g["policy"] == pol]

            def _pair_max(col: str) -> float:
                vals = []
                for role in ("primary", "secondary"):
                    rr = sub[sub["role"] == role]
                    if rr.empty:
                        continue
                    v = rr.iloc[0].get(col)
                    if v is not None and pd.notna(v) and bool(rr.iloc[0].get("completed", False)):
                        vals.append(float(v))
                return float(max(vals)) if len(vals) == 2 else float("nan")

            rec[f"{pol}_T2_duration_s"] = _pair_max("duration_s")
            rec[f"{pol}_T2_request_arrival_s"] = _pair_max("request_to_arrival_s")
            t2 = rec[f"{pol}_T2_request_arrival_s"]
            rec[f"{pol}_deadline_ok"] = bool(math.isfinite(t2) and t2 <= deadline)
        rows.append(rec)
    return pd.DataFrame(rows)


def run_campaign(
    phase: str,
    *,
    force: bool = False,
    include_br: bool = False,
    plan_only: bool = False,
    probes_only: bool = False,
    smoke_n: int | None = None,
    smoke: bool = False,
) -> dict[str, Any]:
    if smoke_n is not None:
        smoke = True
    out: dict[str, Any] = {"phase": phase, "smoke": smoke}
    if not probes_only:
        out["plan"] = plan_routes(phase, force=force, include_br=include_br, smoke_n=smoke_n, smoke=smoke)
    if not plan_only:
        out["probes"] = run_probes(phase, force=force, smoke=smoke)
    return out


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["plan", "probes", "run"])
    p.add_argument("--phase", required=True, choices=["calibration", "primary_test", "spatial_test"])
    p.add_argument("--force", action="store_true")
    p.add_argument("--br", action="store_true")
    args = p.parse_args()
    if args.cmd == "plan":
        print(json.dumps(plan_routes(args.phase, force=args.force, include_br=args.br), indent=2))
    elif args.cmd == "probes":
        print(json.dumps(run_probes(args.phase, force=args.force), indent=2))
    else:
        print(json.dumps(run_campaign(args.phase, force=args.force, include_br=args.br), indent=2))
