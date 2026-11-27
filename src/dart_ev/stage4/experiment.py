"""Corrected Stage 4 development (and holdout) accessibility experiment."""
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

from dart_ev.accessibility.policies import (
    PolicyChoice,
    fixed_pair_worst_loss,
    policy_B1,
    policy_B2,
    policy_B3,
    policy_DART,
)
from dart_ev.accessibility.rcsp import PathResult, energy_constrained_shortest_path, order_statistic_Tk
from dart_ev.accessibility.verify import independent_traverse
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.stage4.drainage import load_stage4_cost_bins
from dart_ev.stage4.replay import sequential_replay
from dart_ev.traffic.costs import EdgeCostModel
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


def _cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))


def _load_freeze() -> dict[str, Any]:
    p = project_root() / "results" / "stage4" / "freeze.json"
    if not p.is_file():
        from dart_ev.stage4.freeze import freeze_stage4

        return freeze_stage4(force=True)
    return json.loads(p.read_text(encoding="utf-8"))


def _energy_fns(alpha: float, p_aux: float, graph, time_of):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        meta = graph.edges[eid]
        return ep.edge_energy_kwh(meta.length_m, time_of(eid))

    return energy_of


def _site_edge(sites: list[dict], sid: str | None) -> str:
    if not sid:
        return ""
    for s in sites:
        if str(s.get("canonical_id")) == sid:
            return str(s.get("snapped_edge") or "")
    return ""


def _choice_for_k(policy_name: str, res: dict[str, PathResult], k: int, deadline_s: float) -> PolicyChoice:
    ranked = [(sid, r) for sid, r in res.items() if r.status == "ok" and math.isfinite(r.time_s)]
    ranked.sort(key=lambda x: (x[1].time_s, x[1].energy_kwh, x[0]))
    times = {sid: (r.time_s if r.status == "ok" else float("inf")) for sid, r in res.items()}
    unresolved = sum(1 for r in res.values() if r.status == "unresolved")
    Tk = order_statistic_Tk(times, k)
    N = sum(1 for t in times.values() if math.isfinite(t) and t <= deadline_s)
    if not ranked:
        st = "unresolved" if unresolved else "infeasible"
        return PolicyChoice(
            policy_name,
            None,
            PathResult((), float("inf"), float("inf"), st),
            float("inf"),
            T_k_s=Tk,
            N_at_deadline=N,
            notes=f"unresolved_sites={unresolved}",
        )
    sid, path = ranked[0]
    sec = ranked[1] if k >= 2 and len(ranked) > 1 else None
    return PolicyChoice(
        policy_name,
        sid,
        path,
        path.time_s,
        secondary_site_id=sec[0] if sec else None,
        secondary_path=sec[1] if sec else None,
        T_k_s=Tk,
        N_at_deadline=N,
        notes=f"unresolved_sites={unresolved}",
    )


def run_stage4_experiment(
    *,
    force: bool = False,
    smoke_n: int | None = None,
    cohort: str = "development",
) -> dict[str, Any]:
    cfg = _cfg()
    freeze = _load_freeze()
    out_dir = project_root() / "results" / "stage4"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = "development" if cohort == "development" else cohort
    out_csv = out_dir / f"{tag}_cases.csv"
    path_csv = out_dir / f"{tag}_paths.csv"
    verify_json = out_dir / f"{tag}_independent_verify.json"
    summary_json = out_dir / f"{tag}_summary.json"
    if out_csv.is_file() and summary_json.is_file() and not force:
        return json.loads(summary_json.read_text(encoding="utf-8"))

    if cohort != "development" and not freeze.get("holdout_unsealed"):
        return {"status": "blocked", "reason": "holdouts_not_unsealed"}

    get_cached_graph.cache_clear()
    graph = get_cached_graph()
    if cohort == "development":
        dests = list(freeze["primary_destinations"])
        scenarios = list(cfg["cohort"]["scenarios_development"])
    elif cohort == "temporal_holdout":
        dests = list(freeze["primary_destinations"])
        scenarios = list(cfg["cohort"]["scenarios_holdout"])
    elif cohort == "spatial_holdout":
        dests = list(freeze["spatial_holdout_destinations"])
        scenarios = list(cfg["cohort"]["scenarios_development"])
    elif cohort == "joint_holdout":
        dests = list(freeze["spatial_holdout_destinations"])
        scenarios = list(cfg["cohort"]["scenarios_holdout"])
    else:
        raise ValueError(cohort)

    if smoke_n is not None:
        dests = dests[:smoke_n]

    departures = cfg["cohort"]["departures_seconds"]
    alpha = float(cfg["energy"]["primary_alpha_kwh_per_km"])
    p_aux = float(cfg["energy"]["primary_p_aux_kw"])
    soc = float(cfg["energy"]["continuation_soc_primary"])
    b = float(cfg["energy"]["safety_margin_primary"])
    usable = float(cfg["vehicle"]["usable_capacity_kwh"])
    B = usable * max(0.0, soc - b)
    age = float(cfg["traffic"]["causal_max_observation_age_s"])
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    label_cap = int(cfg["budget"]["rcsp_label_cap"])
    horizon = float(cfg["simulation"]["total_horizon_s"])
    inventory_version = str(cfg["inventory"]["version"])
    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"], conservative=True, inventory_version=inventory_version
    )
    retain_dart = bool(cfg.get("dart_as_negative_comparator", True))

    case_rows: list[dict[str, Any]] = []
    path_rows: list[dict[str, Any]] = []
    verify_rows: list[dict[str, Any]] = []
    extreme_legs: list[dict[str, Any]] = []
    t0 = time.time()

    for scenario in scenarios:
        logger.info("stage4 cohort=%s scenario=%s dests=%d", cohort, scenario, len(dests))
        bins = load_stage4_cost_bins(scenario)
        cost = EdgeCostModel(graph, scenario_bins=bins)
        hz = min(horizon, cost.horizon_end_s() or horizon)

        for depart_t in departures:
            snap = cost.build_snapshot(float(depart_t), max_age_s=age)
            snap2 = cost.build_snapshot(max(0.0, float(depart_t) - 60.0), max_age_s=age)
            snap3 = cost.build_snapshot(max(0.0, float(depart_t) - 120.0), max_age_s=age)

            def time_causal(eid, _snap=snap):
                tt, _, _ = _snap.travel_time(eid, graph.edges[eid].free_flow_time_s)
                return tt

            def time_ff(eid):
                return graph.edges[eid].free_flow_time_s

            energy_ff = _energy_fns(alpha, p_aux, graph, time_ff)
            energy_c = _energy_fns(alpha, p_aux, graph, time_causal)
            dart_fns = [
                (lambda eid, _s=s: _s.travel_time(eid, graph.edges[eid].free_flow_time_s)[0])
                for s in (snap, snap2, snap3)
            ]

            for dest in dests:
                # Unconstrained fastest (energy ignored) diagnostic
                def huge_budget_energy(eid):
                    return 0.0

                # Site results once
                _, b1_paths = policy_B1(
                    graph, dest, sites, energy_of=energy_ff, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                )
                _, b3_paths = policy_B3(
                    graph,
                    dest,
                    sites,
                    time_of=time_causal,
                    energy_of=energy_c,
                    budget_kwh=B,
                    k=2,
                    deadline_s=deadline,
                    label_cap=label_cap,
                )
                # Energy-binding diagnostic: unconstrained time paths energy vs budget
                bind_notes = []
                for sid, pr in b3_paths.items():
                    if pr.status != "ok":
                        continue
                    site_e = _site_edge(sites, sid)
                    if not site_e:
                        continue
                    # Energy of unconstrained time-shortest path under causal times
                    ut = energy_constrained_shortest_path(
                        graph,
                        dest,
                        site_e,
                        time_of=time_causal,
                        energy_of=huge_budget_energy,
                        budget_kwh=1e9,
                        label_cap=label_cap,
                    )
                    if ut.status == "ok":
                        ee = sum(energy_c(e) for e in ut.edges) if ut.edges else 0.0
                        bind_notes.append(ee <= B + 1e-12)

                for k in (1, 2):
                    b1_choice = _choice_for_k("B1", b1_paths, k, deadline)
                    b3_choice = _choice_for_k("B3", b3_paths, k, deadline)
                    b2_choice = policy_B2(
                        graph,
                        dest,
                        sites,
                        b1_paths=b1_paths,
                        time_of=time_causal,
                        energy_of=energy_c,
                        budget_kwh=B,
                        k=k,
                        deadline_s=deadline,
                    )
                    choices: list[tuple[str, PolicyChoice, dict[str, PathResult] | None]] = [
                        ("B1", b1_choice, b1_paths),
                        ("B2", b2_choice, None),
                        ("B3", b3_choice, b3_paths),
                    ]
                    if retain_dart:
                        dart_choice = policy_DART(
                            graph,
                            dest,
                            sites,
                            snapshot_time_fns=dart_fns,
                            energy_of=energy_c,
                            budget_kwh=B,
                            b3_paths=b3_paths,
                            k=k,
                            deadline_s=deadline,
                        )
                        # Correct DART T_k from its selected ranking set times
                        dart_times = {}
                        if dart_choice.site_id and dart_choice.path.status == "ok":
                            dart_times[dart_choice.site_id] = dart_choice.path.time_s
                        if dart_choice.secondary_site_id and dart_choice.secondary_path and dart_choice.secondary_path.status == "ok":
                            dart_times[dart_choice.secondary_site_id] = dart_choice.secondary_path.time_s
                        # Keep selected-set order statistic from selected paths only for reporting
                        dart_choice.T_k_s = order_statistic_Tk(
                            {**{sid: float("inf") for sid in b3_paths}, **dart_times},
                            k,
                        ) if dart_times else float("inf")
                        # Better: T_k of selected ranked set
                        sel_times = list(dart_times.values())
                        sel_times.sort()
                        dart_choice.T_k_s = sel_times[k - 1] if len(sel_times) >= k else float("inf")
                        choices.append(("DART", dart_choice, None))

                    # H: bounded hindsight on union of B1/B3 evaluable sequential replays
                    union_eval: dict[str, Any] = {}
                    for paths in (b1_paths, b3_paths):
                        for sid, pr in paths.items():
                            if pr.status != "ok":
                                continue
                            rr = sequential_replay(
                                cost, graph, pr, float(depart_t),
                                alpha=alpha, p_aux=p_aux, budget_kwh=B,
                                horizon_s=hz, max_age_s=age, mode="realized",
                            )
                            if rr.status != "ok":
                                continue  # no predicted fallback
                            if sid not in union_eval or rr.time_s < union_eval[sid]["time_s"]:
                                union_eval[sid] = {"time_s": rr.time_s, "path": pr, "energy": rr.energy_kwh}

                    for policy_name, choice, _site_map in choices:
                        def replay_path(pr: PathResult) -> Any:
                            return sequential_replay(
                                cost, graph, pr, float(depart_t),
                                alpha=alpha, p_aux=p_aux, budget_kwh=B,
                                horizon_s=hz, max_age_s=age, mode="realized",
                            )

                        def replay_frozen(pr: PathResult) -> Any:
                            return sequential_replay(
                                cost, graph, pr, float(depart_t),
                                alpha=alpha, p_aux=p_aux, budget_kwh=B,
                                horizon_s=None, max_age_s=None, mode="realized_frozen_departure",
                            )

                        prim = replay_path(choice.path) if choice.path and choice.path.status == "ok" else None
                        sec = (
                            replay_path(choice.secondary_path)
                            if choice.secondary_path and choice.secondary_path.status == "ok"
                            else None
                        )
                        frozen_prim = (
                            replay_frozen(choice.path) if choice.path and choice.path.status == "ok" else None
                        )

                        t_prim = prim.time_s if prim and prim.status == "ok" else float("inf")
                        t_sec = sec.time_s if sec and sec.status == "ok" else float("inf")
                        fixed_worst, _ = fixed_pair_worst_loss([t_prim, t_sec]) if k == 2 else (t_prim, "k1")
                        if k == 1:
                            fixed_worst = t_prim

                        # Persist paths
                        for role, pr, out in (
                            ("primary", choice.path, prim),
                            ("secondary", choice.secondary_path, sec),
                        ):
                            if pr is None or pr.status != "ok":
                                continue
                            path_rows.append(
                                {
                                    "cohort": cohort,
                                    "dest_edge": dest,
                                    "scenario": scenario,
                                    "departure_s": depart_t,
                                    "policy": policy_name,
                                    "k": k,
                                    "role": role,
                                    "site_id": choice.site_id if role == "primary" else choice.secondary_site_id,
                                    "edges": " ".join(pr.edges),
                                    "n_edges": len(pr.edges),
                                    "path_hash": hash_edge_sequence(list(pr.edges)),
                                    "pred_time_s": pr.time_s,
                                    "pred_energy_kwh": pr.energy_kwh,
                                    "seq_time_s": out.time_s if out else float("inf"),
                                    "seq_status": out.status if out else "missing",
                                    "seq_imputed_frac": out.imputed_fraction if out else float("nan"),
                                    "seq_n_observed": out.n_observed if out else 0,
                                    "seq_n_stale": out.n_stale if out else 0,
                                }
                            )
                            if out and out.traversal and out.time_s == out.time_s and (
                                out.time_s > 1800 or out.status == "censored"
                            ):
                                for leg in out.traversal.legs:
                                    if leg.travel_time_s > 300 or leg.horizon_crossed:
                                        extreme_legs.append(
                                            {
                                                "dest_edge": dest,
                                                "scenario": scenario,
                                                "departure_s": depart_t,
                                                "policy": policy_name,
                                                "site_id": choice.site_id if role == "primary" else choice.secondary_site_id,
                                                "edge_id": leg.edge_id,
                                                "entry_t": leg.depart_t,
                                                "tt": leg.travel_time_s,
                                                "source": leg.source,
                                                "sampled_seconds": leg.sampled_seconds,
                                                "interval_begin": leg.interval_begin,
                                                "interval_end": leg.interval_end,
                                            }
                                        )

                        # Independent verify for B1/B3 primary+secondary (matching cost field)
                        if policy_name in {"B1", "B3"} and choice.path and choice.path.status == "ok":
                            v_time = time_ff if policy_name == "B1" else time_causal
                            v_energy = energy_ff if policy_name == "B1" else energy_c
                            for role, pr, sid in (
                                ("primary", choice.path, choice.site_id),
                                ("secondary", choice.secondary_path, choice.secondary_site_id),
                            ):
                                if pr is None or pr.status != "ok" or not sid:
                                    continue
                                stored_hash = hash_edge_sequence(list(pr.edges))
                                vr = independent_traverse(
                                    graph,
                                    list(pr.edges),
                                    origin_edge=dest,
                                    dest_site_edge=_site_edge(sites, sid),
                                    time_of=v_time,
                                    energy_of=v_energy,
                                    budget_kwh=B,
                                    expected_path_id=stored_hash,
                                )
                                verify_rows.append(
                                    {
                                        "dest_edge": dest,
                                        "scenario": scenario,
                                        "departure_s": depart_t,
                                        "policy": policy_name,
                                        "k": k,
                                        "role": role,
                                        "site_id": sid,
                                        "ok": vr.ok,
                                        "reasons": "|".join(vr.reasons),
                                        "recomputed_time_s": vr.recomputed_time_s,
                                        "stored_pred_time_s": pr.time_s,
                                        "time_match": abs(vr.recomputed_time_s - pr.time_s) < 1e-6 if vr.ok else False,
                                    }
                                )

                        case_rows.append(
                            {
                                "cohort": cohort,
                                "dest_edge": dest,
                                "scenario": scenario,
                                "departure_s": depart_t,
                                "policy": policy_name,
                                "k": k,
                                "site_id": choice.site_id,
                                "secondary_site_id": choice.secondary_site_id,
                                "pred_time_s": choice.path.time_s if choice.path else float("inf"),
                                "T_k_pred_s": choice.T_k_s,
                                "N_deadline": choice.N_at_deadline,
                                "seq_primary_s": t_prim,
                                "seq_secondary_s": t_sec,
                                "fixed_pair_worst_s": fixed_worst,
                                "frozen_departure_primary_s": (
                                    frozen_prim.time_s if frozen_prim and frozen_prim.status == "ok" else float("inf")
                                ),
                                "seq_status_primary": prim.status if prim else "missing",
                                "seq_status_secondary": sec.status if sec else "missing",
                                "imputed_frac_primary": prim.imputed_fraction if prim else float("nan"),
                                "budget_kwh": B,
                                "soc": soc,
                                "margin": b,
                                "horizon_s": hz,
                                "path_hash_primary": hash_edge_sequence(list(choice.path.edges)) if choice.path else "",
                                "path_hash_secondary": (
                                    hash_edge_sequence(list(choice.secondary_path.edges))
                                    if choice.secondary_path
                                    else ""
                                ),
                                "status": choice.path.status if choice.path else "missing",
                                "energy_unconstrained_feasible_all_b3": all(bind_notes) if bind_notes else None,
                                "notes": choice.notes,
                            }
                        )

                    # H rows
                    if union_eval:
                        ranked_h = sorted(union_eval.items(), key=lambda x: (x[1]["time_s"], x[0]))
                        for k in (1, 2):
                            if len(ranked_h) < k:
                                continue
                            top = ranked_h[:k]
                            times = [x[1]["time_s"] for x in top]
                            case_rows.append(
                                {
                                    "cohort": cohort,
                                    "dest_edge": dest,
                                    "scenario": scenario,
                                    "departure_s": depart_t,
                                    "policy": "H",
                                    "k": k,
                                    "site_id": top[0][0],
                                    "secondary_site_id": top[1][0] if k == 2 else None,
                                    "pred_time_s": float("nan"),
                                    "T_k_pred_s": float("nan"),
                                    "N_deadline": 0,
                                    "seq_primary_s": times[0],
                                    "seq_secondary_s": times[1] if k == 2 else float("inf"),
                                    "fixed_pair_worst_s": max(times) if k == 2 else times[0],
                                    "frozen_departure_primary_s": float("nan"),
                                    "seq_status_primary": "ok",
                                    "seq_status_secondary": "ok" if k == 2 else "missing",
                                    "imputed_frac_primary": float("nan"),
                                    "budget_kwh": B,
                                    "soc": soc,
                                    "margin": b,
                                    "horizon_s": hz,
                                    "path_hash_primary": hash_edge_sequence(list(top[0][1]["path"].edges)),
                                    "path_hash_secondary": (
                                        hash_edge_sequence(list(top[1][1]["path"].edges)) if k == 2 else ""
                                    ),
                                    "status": "ok",
                                    "energy_unconstrained_feasible_all_b3": None,
                                    "notes": "bounded_hindsight_union_sequential_only",
                                }
                            )

    df = pd.DataFrame(case_rows)
    df.to_csv(out_csv, index=False)
    pd.DataFrame(path_rows).to_csv(path_csv, index=False)
    if extreme_legs:
        pd.DataFrame(extreme_legs).to_csv(out_dir / f"{tag}_extreme_legs.csv", index=False)

    vdf = pd.DataFrame(verify_rows)
    verify_summary = {
        "status": "ok",
        "n_checked": int(len(vdf)),
        "n_ok": int(vdf["ok"].sum()) if not vdf.empty else 0,
        "match_fraction": float(vdf["ok"].mean()) if not vdf.empty else 0.0,
        "time_match_fraction": float(vdf["time_match"].mean()) if not vdf.empty and "time_match" in vdf else 0.0,
        "failures_sample": vdf.loc[~vdf["ok"]].head(20).to_dict(orient="records") if not vdf.empty else [],
    }
    atomic_write_json(verify_json, verify_summary)

    from dart_ev.stage4.gates import compute_stage4_gates

    summary = compute_stage4_gates(df, cfg, elapsed=time.time() - t0, n_dest=len(dests), verify=verify_summary, cohort=cohort)
    atomic_write_json(summary_json, summary)
    if cohort == "development":
        atomic_write_json(project_root() / "reports" / "stage4" / "DEVELOPMENT_RESULTS.json", summary)
    return summary
