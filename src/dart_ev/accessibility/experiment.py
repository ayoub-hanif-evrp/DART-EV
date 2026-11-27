"""Stage 3 primary accessibility experiment."""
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
    policy_B0,
    policy_B1,
    policy_B2,
    policy_B3,
    policy_DART,
    realized_time,
    worst_single_site_loss,
)
from dart_ev.accessibility.rcsp import PathResult
from dart_ev.accessibility.verify import independent_traverse
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence

logger = logging.getLogger(__name__)


def _cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage3.yaml").read_text(encoding="utf-8"))


def _destinations() -> list[str]:
    manifest = project_root() / "results" / "stage3" / "prior_evidence_manifest.json"
    if manifest.is_file():
        return list(json.loads(manifest.read_text(encoding="utf-8"))["primary_destinations"])
    ta = pd.read_csv(project_root() / "results" / "stage2" / "time_accessibility_rows.csv")
    return sorted(ta["dest_edge"].astype(str).unique())


def _energy_fns(alpha: float, p_aux: float, graph, time_of):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        meta = graph.edges[eid]
        tt = time_of(eid)
        return ep.edge_energy_kwh(meta.length_m, tt)

    return energy_of


def run_stage3_experiment(
    *,
    force: bool = False,
    smoke_n: int | None = None,
    sensitivities: bool = False,
) -> dict[str, Any]:
    cfg = _cfg()
    out_dir = project_root() / "results" / "stage3"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "primary_cases.csv"
    frontier_csv = out_dir / "site_frontiers.csv"
    verify_json = out_dir / "independent_verify.json"
    summary_json = out_dir / "development_summary.json"
    if out_csv.is_file() and summary_json.is_file() and not force:
        return json.loads(summary_json.read_text(encoding="utf-8"))

    get_cached_graph.cache_clear()
    graph = get_cached_graph()
    dests = _destinations()
    if smoke_n is not None:
        dests = dests[:smoke_n]

    scenarios = cfg["cohort"]["scenarios"]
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
    inventory_version = str(cfg["inventory"]["version"])
    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"], conservative=True, inventory_version=inventory_version
    )
    k_vals = list(cfg["redundancy_k"])

    case_rows: list[dict[str, Any]] = []
    frontier_rows: list[dict[str, Any]] = []
    verify_rows: list[dict[str, Any]] = []
    t0 = time.time()

    for scenario in scenarios:
        logger.info("stage3 scenario=%s dests=%d B=%.4f", scenario, len(dests), B)
        bins = load_scenario_cost_bins(scenario)
        cost = EdgeCostModel(graph, scenario_bins=bins)
        for depart_t in departures:
            snap = cost.build_snapshot(float(depart_t), max_age_s=age)
            # Extra completed snapshots for DART (as_of - 60, as_of - 120) if available
            snap2 = cost.build_snapshot(max(0.0, float(depart_t) - 60.0), max_age_s=age)
            snap3 = cost.build_snapshot(max(0.0, float(depart_t) - 120.0), max_age_s=age)

            def time_causal(eid, _snap=snap):
                meta = graph.edges[eid]
                tt, _, _ = _snap.travel_time(eid, meta.free_flow_time_s)
                return tt

            def time_ff(eid):
                return graph.edges[eid].free_flow_time_s

            def time_realized_factory(entry_t: float):
                def time_realized(eid):
                    tt, _, _, _ = cost._realized_tt(eid, entry_t)
                    return tt if math.isfinite(tt) and tt > 0 else graph.edges[eid].free_flow_time_s

                return time_realized

            energy_ff = _energy_fns(alpha, p_aux, graph, time_ff)
            energy_c = _energy_fns(alpha, p_aux, graph, time_causal)

            dart_fns = []
            for s in (snap, snap2, snap3):
                dart_fns.append(lambda eid, _s=s: _s.travel_time(eid, graph.edges[eid].free_flow_time_s)[0])

            for dest in dests:
                # B1
                b1_choice, b1_paths = policy_B1(
                    graph, dest, sites, energy_of=energy_ff, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                )
                # B3
                b3_choice, b3_paths = policy_B3(
                    graph, dest, sites, time_of=time_causal, energy_of=energy_c, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                )
                b2_choice = policy_B2(
                    graph, dest, sites, b1_paths=b1_paths, time_of=time_causal, energy_of=energy_c, budget_kwh=B, k=2, deadline_s=deadline
                )
                b0_choice = policy_B0(graph, dest, sites)
                dart_choice = policy_DART(
                    graph, dest, sites, snapshot_time_fns=dart_fns, energy_of=energy_c, budget_kwh=B, b3_paths=b3_paths, k=2, deadline_s=deadline
                )

                # Realized evaluator at departure (approx entry)
                time_r = time_realized_factory(float(depart_t))
                energy_r = _energy_fns(alpha, p_aux, graph, time_r)

                def real_fn(pr, _tr=time_r, _er=energy_r):
                    return realized_time(pr, _tr, _er, B)

                # H: best realized among union of B1/B3 paths
                union: dict[str, Any] = {}
                for paths in (b1_paths, b3_paths):
                    for sid, pr in paths.items():
                        if pr.status != "ok":
                            continue
                        rr = real_fn(pr)
                        if sid not in union or (rr.status == "ok" and rr.time_s < union[sid].time_s):
                            union[sid] = rr if rr.status == "ok" else pr
                h_ranked = sorted(
                    [(s, r) for s, r in union.items() if getattr(r, "status", "ok") == "ok"],
                    key=lambda x: (x[1].time_s, x[0]),
                )
                h_site = h_ranked[0][0] if h_ranked else None
                h_path = h_ranked[0][1] if h_ranked else None

                # Frontiers
                for sid, pr in b3_paths.items():
                    frontier_rows.append(
                        {
                            "dest_edge": dest,
                            "scenario": scenario,
                            "departure_s": depart_t,
                            "site_id": sid,
                            "pred_time_s": pr.time_s if pr.status == "ok" else float("inf"),
                            "pred_energy_kwh": pr.energy_kwh if pr.status == "ok" else float("inf"),
                            "status": pr.status,
                            "certified": pr.certified,
                            "path_hash": hash_edge_sequence(list(pr.edges)),
                            "n_edges": len(pr.edges),
                        }
                    )

                # Outages: delete each site from B3 set
                site_ids = [str(s.get("canonical_id")) for s in sites]
                for drop in site_ids:
                    remain = {sid: pr for sid, pr in b3_paths.items() if sid != drop and pr.status == "ok"}
                    if not remain:
                        outage_t = float("inf")
                    else:
                        best = min(remain.values(), key=lambda p: p.time_s)
                        outage_t = real_fn(best).time_s

                    case_rows.append(
                        {
                            "dest_edge": dest,
                            "scenario": scenario,
                            "departure_s": depart_t,
                            "policy": "B3_outage",
                            "outage_site": drop,
                            "k": 1,
                            "pred_time_s": float("nan"),
                            "realized_time_s": outage_t,
                            "budget_kwh": B,
                            "soc": soc,
                        }
                    )

                for policy_name, choice in [
                    ("B0", b0_choice),
                    ("B1", b1_choice),
                    ("B2", b2_choice),
                    ("B3", b3_choice),
                    ("DART", dart_choice),
                ]:
                    for k in k_vals:
                        if policy_name == "B0":
                            pred_t = choice.rank_score
                            real_t = float("nan")
                            wloss = float("nan")
                        else:
                            pred_t = choice.path.time_s if choice.path.status == "ok" else float("inf")
                            real = real_fn(choice.path) if choice.path else None
                            real_t = real.time_s if real and real.status == "ok" else float("inf")
                            if k == 2:
                                wloss, _ = worst_single_site_loss(choice, real_fn)
                            else:
                                wloss = real_t

                        # Independent verify for B3 primary path
                        if policy_name == "B3" and k == 1 and choice.site_id and choice.path.status == "ok":
                            site_edge = next(
                                (str(s.get("snapped_edge")) for s in sites if str(s.get("canonical_id")) == choice.site_id),
                                "",
                            )
                            vr = independent_traverse(
                                graph,
                                list(choice.path.edges),
                                origin_edge=dest,
                                dest_site_edge=site_edge,
                                time_of=time_causal,
                                energy_of=energy_c,
                                budget_kwh=B,
                                expected_path_id=hash_edge_sequence(list(choice.path.edges)),
                            )
                            verify_rows.append(
                                {
                                    "dest_edge": dest,
                                    "scenario": scenario,
                                    "departure_s": depart_t,
                                    "site_id": choice.site_id,
                                    "ok": vr.ok,
                                    "reasons": "|".join(vr.reasons),
                                    "recomputed_time_s": vr.recomputed_time_s,
                                }
                            )

                        case_rows.append(
                            {
                                "dest_edge": dest,
                                "scenario": scenario,
                                "departure_s": depart_t,
                                "profile": cfg["vehicle"]["primary_profile"],
                                "policy": policy_name,
                                "k": k,
                                "site_id": choice.site_id,
                                "secondary_site_id": choice.secondary_site_id,
                                "pred_time_s": pred_t,
                                "realized_time_s": real_t if policy_name != "B0" else float("nan"),
                                "worst_single_site_loss_s": wloss if policy_name != "B0" else float("nan"),
                                "T_k_pred_s": choice.T_k_s,
                                "N_deadline": choice.N_at_deadline,
                                "pred_covered_15min": bool(choice.T_k_s <= deadline) if math.isfinite(choice.T_k_s) else False,
                                "budget_kwh": B,
                                "soc": soc,
                                "margin": b,
                                "inventory_version": inventory_version,
                                "path_hash": hash_edge_sequence(list(choice.path.edges)) if choice.path else "",
                                "status": choice.path.status if choice.path else "missing",
                                "notes": choice.notes,
                            }
                        )

                # H row
                if h_path is not None:
                    case_rows.append(
                        {
                            "dest_edge": dest,
                            "scenario": scenario,
                            "departure_s": depart_t,
                            "profile": cfg["vehicle"]["primary_profile"],
                            "policy": "H",
                            "k": 1,
                            "site_id": h_site,
                            "secondary_site_id": None,
                            "pred_time_s": float("nan"),
                            "realized_time_s": h_path.time_s,
                            "worst_single_site_loss_s": float("nan"),
                            "T_k_pred_s": float("nan"),
                            "N_deadline": 0,
                            "pred_covered_15min": False,
                            "budget_kwh": B,
                            "soc": soc,
                            "margin": b,
                            "inventory_version": inventory_version,
                            "path_hash": hash_edge_sequence(list(getattr(h_path, "edges", []) or [])),
                            "status": "ok",
                            "notes": "bounded_hindsight_union",
                        }
                    )

    df = pd.DataFrame(case_rows)
    df.to_csv(out_csv, index=False)
    pd.DataFrame(frontier_rows).to_csv(frontier_csv, index=False)
    vdf = pd.DataFrame(verify_rows)
    verify_summary = {
        "status": "ok",
        "n_checked": int(len(vdf)),
        "n_ok": int(vdf["ok"].sum()) if not vdf.empty else 0,
        "match_fraction": float(vdf["ok"].mean()) if not vdf.empty else 0.0,
        "failures_sample": vdf.loc[~vdf["ok"]].head(20).to_dict(orient="records") if not vdf.empty else [],
    }
    atomic_write_json(verify_json, verify_summary)

    summary = _compute_summary(df, cfg, time.time() - t0, len(dests), verify_summary)
    atomic_write_json(summary_json, summary)
    atomic_write_json(project_root() / "reports" / "stage3" / "DEVELOPMENT_RESULTS.json", summary)
    return summary


def _compute_summary(df: pd.DataFrame, cfg: dict, elapsed: float, n_dest: int, verify: dict) -> dict[str, Any]:
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    primary = df[df["policy"].isin(["B1", "B2", "B3", "DART"])].copy()

    # Gate B: matched T2 between regimes at same departure
    b3 = df[(df["policy"] == "B3") & (df["k"] == 2)].copy()
    dest_hits = 0
    dest_cov = 0
    dests = b3["dest_edge"].unique()
    for dest in dests:
        for dep in b3["departure_s"].unique():
            sub = b3[(b3["dest_edge"] == dest) & (b3["departure_s"] == dep)]
            vals = sub["T_k_pred_s"].replace([np.inf, -np.inf], np.nan).dropna()
            if len(vals) == 0:
                continue
            dest_cov += 1  # counted per dest-dep; aggregate later
            break
    # Better: per destination, across regimes at fixed departure 900
    numer_B = 0
    denom_B = 0
    usable_cases = 0
    planned = n_dest * 3 * 3  # dest x scenario x dep for T_k rows roughly
    for dest in dests:
        ok_any = False
        hit = False
        for dep in sorted(b3["departure_s"].unique()):
            sub = b3[(b3["dest_edge"] == dest) & (b3["departure_s"] == dep)]
            piv = sub.groupby("scenario")["T_k_pred_s"].median()
            vals = piv.replace([np.inf, -np.inf], np.nan).dropna()
            if len(vals) >= 2:
                ok_any = True
                base = float(vals.min())
                spread = float(vals.max() - vals.min())
                if base > 0 and spread >= 60 and spread / base >= 0.10:
                    hit = True
        if ok_any:
            denom_B += 1
            usable_cases += 1
            if hit:
                numer_B += 1
    coverage_B = denom_B / n_dest if n_dest else 0.0
    gate_B = (numer_B / denom_B >= 0.20) if denom_B else False
    gate_B = gate_B and coverage_B >= 0.80

    # Gate C: B3 vs B1 realized worst-loss k=2
    rows_c = []
    for (dest, sc, dep), g in df.groupby(["dest_edge", "scenario", "departure_s"]):
        b1 = g[(g["policy"] == "B1") & (g["k"] == 2)]
        b3r = g[(g["policy"] == "B3") & (g["k"] == 2)]
        if b1.empty or b3r.empty:
            continue
        t1 = float(b1.iloc[0]["worst_single_site_loss_s"])
        t3 = float(b3r.iloc[0]["worst_single_site_loss_s"])
        if not (math.isfinite(t1) and math.isfinite(t3)):
            continue
        rows_c.append({"dest_edge": dest, "delta": t1 - t3, "b1": t1, "b3": t3})
    cdf = pd.DataFrame(rows_c)
    median_c = float(cdf["delta"].median()) if not cdf.empty else 0.0
    dest_gain = (
        cdf.groupby("dest_edge")["delta"].median() >= 60
    )
    frac_gain = float(dest_gain.mean()) if len(dest_gain) else 0.0

    # Misclassification B1 vs realized coverage on B1 paths at 15 min
    def _confusion(policy: str) -> dict[str, float]:
        sub = df[(df["policy"] == policy) & (df["k"] == 2)]
        if sub.empty:
            return {"fp": 0, "fn": 0, "n": 0}
        pred = sub["T_k_pred_s"] <= deadline
        # realized coverage proxy: worst_single_site_loss <= deadline
        real = sub["worst_single_site_loss_s"] <= deadline
        fp = float(((pred) & (~real)).mean()) if len(sub) else 0.0
        fn = float(((~pred) & (real)).mean()) if len(sub) else 0.0
        return {"fp_rate": fp, "fn_rate": fn, "n": int(len(sub))}

    conf_b1 = _confusion("B1")
    conf_b3 = _confusion("B3")
    fp_reduction_pp = (conf_b1.get("fp_rate", 0) - conf_b3.get("fp_rate", 0)) * 100

    gate_C = (median_c >= 60 and frac_gain >= 0.10) or (
        fp_reduction_pp >= 5.0 and (conf_b3.get("fn_rate", 0) - conf_b1.get("fn_rate", 0)) * 100 <= 5.0
    )

    # Gate D: DART vs B3
    rows_d = []
    for (dest, sc, dep), g in df.groupby(["dest_edge", "scenario", "departure_s"]):
        drow = g[(g["policy"] == "DART") & (g["k"] == 2)]
        brow = g[(g["policy"] == "B3") & (g["k"] == 2)]
        if drow.empty or brow.empty:
            continue
        td = float(drow.iloc[0]["worst_single_site_loss_s"])
        tb = float(brow.iloc[0]["worst_single_site_loss_s"])
        if math.isfinite(td) and math.isfinite(tb):
            rows_d.append({"dest_edge": dest, "delta": tb - td})
    ddf = pd.DataFrame(rows_d)
    median_d = float(ddf["delta"].median()) if not ddf.empty else 0.0
    dest_pos = ddf.groupby("dest_edge")["delta"].median() > 0 if not ddf.empty else pd.Series(dtype=float)
    frac_pos = float(dest_pos.mean()) if len(dest_pos) else 0.0
    gate_D = median_d >= 30 and frac_pos >= 0.50

    gate_A = verify.get("match_fraction", 0) >= 0.95 and verify.get("n_checked", 0) > 0

    if not gate_A:
        verdict = "BLOCKED"
    elif gate_A and gate_B and gate_C and gate_D:
        verdict = "GO-METHOD"
    elif gate_A and gate_B and gate_C:
        verdict = "GO-ANALYSIS"
    elif gate_A and gate_B:
        verdict = "NO-GO-METHOD-DESCRIPTIVE-ONLY"
    else:
        verdict = "NO-GO"

    return {
        "status": "ok",
        "elapsed_s": elapsed,
        "n_destinations": n_dest,
        "n_case_rows": int(len(df)),
        "budget_kwh": float(df["budget_kwh"].iloc[0]) if not df.empty else None,
        "verify": verify,
        "gate_A": {"passed": gate_A, **verify},
        "gate_B": {
            "passed": gate_B,
            "numerator": numer_B,
            "denominator": denom_B,
            "coverage": coverage_B,
        },
        "gate_C": {
            "passed": gate_C,
            "median_B1_minus_B3_worstloss_s": median_c,
            "dest_fraction_ge_60s": frac_gain,
            "fp_reduction_pp_B1_to_B3": fp_reduction_pp,
            "confusion_B1": conf_b1,
            "confusion_B3": conf_b3,
            "n_paired": int(len(cdf)),
        },
        "gate_D": {
            "passed": gate_D,
            "median_B3_minus_DART_worstloss_s": median_d,
            "dest_positive_fraction": frac_pos,
            "n_paired": int(len(ddf)),
        },
        "verdict": verdict,
        "old_G4_G6": "FAIL_unchanged",
    }
