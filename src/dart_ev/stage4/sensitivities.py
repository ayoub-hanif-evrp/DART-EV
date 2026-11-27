"""Stage 4 bounded sensitivities on geographically stratified destinations."""
from __future__ import annotations

import json
import logging
import math
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from dart_ev.accessibility.policies import policy_B1, policy_B3
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.stage4.drainage import load_stage4_cost_bins
from dart_ev.stage4.replay import sequential_replay
from dart_ev.stage4.speed_integrate import compare_replay_modes
from dart_ev.traffic.costs import EdgeCostModel
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


def _cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))


def _freeze() -> dict[str, Any]:
    return json.loads((project_root() / "results" / "stage4" / "freeze.json").read_text(encoding="utf-8"))


def _energy_fns(alpha, p_aux, graph, time_of):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        return ep.edge_energy_kwh(graph.edges[eid].length_m, time_of(eid))

    return energy_of


def run_stage4_sensitivities(*, force: bool = False, n_dest: int = 12) -> dict[str, Any]:
    cfg = _cfg()
    freeze = _freeze()
    out_dir = project_root() / "results" / "stage4"
    out_csv = out_dir / "sensitivity_cases.csv"
    summary_path = out_dir / "sensitivity_summary.json"
    if out_csv.is_file() and summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    # Prefer frozen probe destinations (outcome-independent geo hash spread)
    dests = list(freeze.get("probe_destinations_dev") or freeze["primary_destinations"])[:n_dest]
    scenarios = list(cfg["cohort"]["scenarios_development"])
    departures = list(cfg["cohort"]["departures_seconds"])
    usable = float(cfg["vehicle"]["usable_capacity_kwh"])
    alpha0 = float(cfg["energy"]["primary_alpha_kwh_per_km"])
    label_cap = int(cfg["budget"]["rcsp_label_cap"])
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    horizon = float(cfg["simulation"]["total_horizon_s"])
    inventory_version = str(cfg["inventory"]["version"])

    get_cached_graph.cache_clear()
    graph = get_cached_graph()
    sites_type2 = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"], conservative=True, inventory_version=inventory_version
    )
    sites_ccs = load_sites_for_profile(
        cfg["vehicle"]["secondary_ccs_profile"], conservative=False, inventory_version=inventory_version
    )

    axes: list[dict[str, Any]] = []
    axes.append({"axis": "primary", "soc": 0.30, "margin": 0.05, "age_s": 300.0, "p_aux": 0.0, "inventory": "type2", "profile": cfg["vehicle"]["primary_profile"]})
    for soc in cfg["energy"]["continuation_soc_sensitivity"]:
        axes.append({"axis": "soc", "soc": float(soc), "margin": 0.05, "age_s": 300.0, "p_aux": 0.0, "inventory": "type2", "profile": cfg["vehicle"]["primary_profile"]})
    for m in cfg["energy"]["safety_margin_sensitivity"]:
        axes.append({"axis": "margin", "soc": 0.30, "margin": float(m), "age_s": 300.0, "p_aux": 0.0, "inventory": "type2", "profile": cfg["vehicle"]["primary_profile"]})
    for age in cfg["traffic"]["age_sensitivity_s"]:
        axes.append({"axis": "age", "soc": 0.30, "margin": 0.05, "age_s": float(age), "p_aux": 0.0, "inventory": "type2", "profile": cfg["vehicle"]["primary_profile"]})
    for paux in cfg["energy"]["sensitivity_p_aux_kw"]:
        axes.append({"axis": "p_aux", "soc": 0.30, "margin": 0.05, "age_s": 300.0, "p_aux": float(paux), "inventory": "type2", "profile": cfg["vehicle"]["primary_profile"]})
    axes.append({"axis": "ccs_inventory", "soc": 0.30, "margin": 0.05, "age_s": 300.0, "p_aux": 0.0, "inventory": "ccs_expanded", "profile": cfg["vehicle"]["secondary_ccs_profile"]})

    rows: list[dict[str, Any]] = []
    speed_rows: list[dict[str, Any]] = []
    outage_rows: list[dict[str, Any]] = []
    t0 = time.time()

    for axis in axes:
        soc, b, age, p_aux = float(axis["soc"]), float(axis["margin"]), float(axis["age_s"]), float(axis["p_aux"])
        B = usable * max(0.0, soc - b)
        sites = sites_ccs if axis["inventory"] == "ccs_expanded" else sites_type2
        logger.info("sens axis=%s soc=%.2f margin=%.2f age=%.0f p_aux=%.2f B=%.3f inv=%s", axis["axis"], soc, b, age, p_aux, B, axis["inventory"])
        for scenario in scenarios:
            bins = load_stage4_cost_bins(scenario)
            cost = EdgeCostModel(graph, scenario_bins=bins)
            hz = min(horizon, cost.horizon_end_s() or horizon)
            for depart_t in departures:
                snap = cost.build_snapshot(float(depart_t), max_age_s=age)

                def time_causal(eid, _snap=snap):
                    tt, _, _ = _snap.travel_time(eid, graph.edges[eid].free_flow_time_s)
                    return tt

                def time_ff(eid):
                    return graph.edges[eid].free_flow_time_s

                energy_ff = _energy_fns(alpha0, p_aux, graph, time_ff)
                energy_c = _energy_fns(alpha0, p_aux, graph, time_causal)

                for dest in dests:
                    b1_choice, b1_paths = policy_B1(
                        graph, dest, sites, energy_of=energy_ff, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                    )
                    b3_choice, b3_paths = policy_B3(
                        graph, dest, sites, time_of=time_causal, energy_of=energy_c, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                    )

                    # True energy-binding: unconstrained time path energy vs budget for each site
                    bind_flags = []
                    for sid, pr in b3_paths.items():
                        if pr.status != "ok":
                            continue
                        # zero-energy RCSP = time SP
                        from dart_ev.accessibility.rcsp import energy_constrained_shortest_path

                        se = next((str(s.get("snapped_edge")) for s in sites if str(s.get("canonical_id")) == sid), "")
                        if not se:
                            continue
                        ut = energy_constrained_shortest_path(
                            graph, dest, se, time_of=time_causal, energy_of=lambda e: 0.0, budget_kwh=1e9, label_cap=label_cap
                        )
                        if ut.status == "ok":
                            ee = sum(energy_c(e) for e in ut.edges)
                            bind_flags.append(ee > B + 1e-12)

                    for policy_name, choice in (("B1", b1_choice), ("B3", b3_choice)):
                        for k in (1, 2):
                            # recompute T_k from site map
                            from dart_ev.accessibility.rcsp import order_statistic_Tk

                            paths = b1_paths if policy_name == "B1" else b3_paths
                            times = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in paths.items()}
                            Tk = order_statistic_Tk(times, k)
                            prim = sequential_replay(
                                cost, graph, choice.path, float(depart_t), alpha=alpha0, p_aux=p_aux, budget_kwh=B, horizon_s=hz, max_age_s=age
                            ) if choice.path and choice.path.status == "ok" else None
                            sec = None
                            if k == 2 and choice.secondary_path and choice.secondary_path.status == "ok":
                                sec = sequential_replay(
                                    cost, graph, choice.secondary_path, float(depart_t), alpha=alpha0, p_aux=p_aux, budget_kwh=B, horizon_s=hz, max_age_s=age
                                )
                            t1 = prim.time_s if prim and prim.status == "ok" else float("inf")
                            t2 = sec.time_s if sec and sec.status == "ok" else float("inf")
                            fixed = max(t1, t2) if math.isfinite(t1) and math.isfinite(t2) else (t1 if k == 1 else float("inf"))
                            rows.append(
                                {
                                    "axis": axis["axis"],
                                    "dest_edge": dest,
                                    "scenario": scenario,
                                    "departure_s": depart_t,
                                    "policy": policy_name,
                                    "k": k,
                                    "soc": soc,
                                    "margin": b,
                                    "age_s": age,
                                    "p_aux_kw": p_aux,
                                    "inventory": axis["inventory"],
                                    "profile": axis["profile"],
                                    "budget_kwh": B,
                                    "T_k_pred_s": Tk,
                                    "fixed_pair_worst_s": fixed if k == 2 else t1,
                                    "seq_status": prim.status if prim else "missing",
                                    "energy_binding_any_site": bool(any(bind_flags)) if bind_flags else False,
                                    "frac_sites_binding": float(np.mean(bind_flags)) if bind_flags else 0.0,
                                    "path_hash": hash_edge_sequence(list(choice.path.edges)) if choice.path else "",
                                }
                            )

                    # Outages on primary axis only
                    if axis["axis"] == "primary":
                        for drop in [str(s.get("canonical_id")) for s in sites]:
                            remain = {sid: pr for sid, pr in b3_paths.items() if sid != drop and pr.status == "ok"}
                            if not remain:
                                outage_rows.append({"dest_edge": dest, "scenario": scenario, "departure_s": depart_t, "outage_site": drop, "best_seq_s": float("inf")})
                                continue
                            best_pr = min(remain.values(), key=lambda p: p.time_s)
                            rr = sequential_replay(cost, graph, best_pr, float(depart_t), alpha=alpha0, p_aux=0.0, budget_kwh=B, horizon_s=hz, max_age_s=age)
                            outage_rows.append({"dest_edge": dest, "scenario": scenario, "departure_s": depart_t, "outage_site": drop, "best_seq_s": rr.time_s if rr.status == "ok" else float("inf")})

                    # Speed-integrated comparison on B3 primary path (primary axis)
                    if axis["axis"] == "primary" and b3_choice.path and b3_choice.path.status == "ok":
                        cmp = compare_replay_modes(cost, graph, list(b3_choice.path.edges), float(depart_t), hz)
                        speed_rows.append({"dest_edge": dest, "scenario": scenario, "departure_s": depart_t, **cmp})

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    pd.DataFrame(outage_rows).to_csv(out_dir / "sensitivity_outages.csv", index=False)
    sdf = pd.DataFrame(speed_rows)
    sdf.to_csv(out_dir / "sensitivity_speed_integrate.csv", index=False)

    soc_sat = []
    for soc, g in df[(df.axis.isin(["primary", "soc"])) & (df.policy == "B3") & (df.k == 2)].groupby("soc"):
        finite = np.isfinite(g["T_k_pred_s"].replace([np.inf, -np.inf], np.nan))
        soc_sat.append(
            {
                "soc": float(soc),
                "frac_finite_T2": float(finite.mean()),
                "frac_energy_binding_any": float(g["energy_binding_any_site"].mean()),
                "median_fixed_pair_s": float(g.loc[np.isfinite(g.fixed_pair_worst_s), "fixed_pair_worst_s"].median()) if np.isfinite(g.fixed_pair_worst_s).any() else float("nan"),
            }
        )
    age_dv = []
    for age, g in df[(df.axis.isin(["primary", "age"])) & (df.k == 2)].groupby("age_s"):
        deltas = []
        for (dest, sc, dep), gg in g.groupby(["dest_edge", "scenario", "departure_s"]):
            b1 = gg[gg.policy == "B1"]
            b3 = gg[gg.policy == "B3"]
            if b1.empty or b3.empty:
                continue
            t1, t3 = float(b1.iloc[0].fixed_pair_worst_s), float(b3.iloc[0].fixed_pair_worst_s)
            if math.isfinite(t1) and math.isfinite(t3):
                deltas.append(t1 - t3)
        age_dv.append({"age_s": float(age), "median_B1_minus_B3_s": float(np.median(deltas)) if deltas else float("nan"), "n": len(deltas)})

    summary = {
        "status": "ok",
        "elapsed_s": time.time() - t0,
        "n_destinations": len(dests),
        "n_rows": int(len(df)),
        "soc_saturation": soc_sat,
        "age_decision_value": age_dv,
        "speed_integrate_median_delta_s": float(sdf["delta_speed_minus_seq_s"].median()) if not sdf.empty else None,
        "speed_integrate_n": int(len(sdf)),
        "p_aux_note": "Engineering sensitivities only; not fit to gates.",
        "ccs_note": "CCS-expanded inventory / Megane profile is labeled sensitivity, not primary.",
    }
    atomic_write_json(summary_path, summary)
    return summary
