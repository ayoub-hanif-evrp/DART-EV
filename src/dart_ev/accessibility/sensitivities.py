"""Bounded Stage 3 sensitivities (SOC, margin, age) on a controlled destination subset."""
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

from dart_ev.accessibility.policies import policy_B1, policy_B3, worst_single_site_loss, realized_time
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def _cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage3.yaml").read_text(encoding="utf-8"))


def _destinations(n: int) -> list[str]:
    manifest = project_root() / "results" / "stage3" / "prior_evidence_manifest.json"
    if manifest.is_file():
        dests = list(json.loads(manifest.read_text(encoding="utf-8"))["primary_destinations"])
    else:
        ta = pd.read_csv(project_root() / "results" / "stage2" / "time_accessibility_rows.csv")
        dests = sorted(ta["dest_edge"].astype(str).unique())
    return dests[:n]


def _energy_fns(alpha: float, p_aux: float, graph, time_of):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        meta = graph.edges[eid]
        tt = time_of(eid)
        return ep.edge_energy_kwh(meta.length_m, tt)

    return energy_of


def run_stage3_sensitivities(*, force: bool = False, n_dest: int = 10) -> dict[str, Any]:
    """Controlled batch: first n_dest destinations × declared SOC/margin/age axes."""
    out_dir = project_root() / "results" / "stage3"
    out_csv = out_dir / "sensitivity_cases.csv"
    summary_path = out_dir / "sensitivity_summary.json"
    if out_csv.is_file() and summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    cfg = _cfg()
    get_cached_graph.cache_clear()
    graph = get_cached_graph()
    dests = _destinations(n_dest)
    scenarios = cfg["cohort"]["scenarios"]
    departures = cfg["cohort"]["departures_seconds"]
    alpha = float(cfg["energy"]["primary_alpha_kwh_per_km"])
    p_aux = float(cfg["energy"]["primary_p_aux_kw"])
    usable = float(cfg["vehicle"]["usable_capacity_kwh"])
    label_cap = int(cfg["budget"]["rcsp_label_cap"])
    deadline = float(cfg["primary_deadline_minutes"]) * 60.0
    inventory_version = str(cfg["inventory"]["version"])
    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"], conservative=True, inventory_version=inventory_version
    )

    axes: list[dict[str, Any]] = []
    # Primary reference point
    axes.append(
        {
            "axis": "primary",
            "soc": float(cfg["energy"]["continuation_soc_primary"]),
            "margin": float(cfg["energy"]["safety_margin_primary"]),
            "age_s": float(cfg["traffic"]["causal_max_observation_age_s"]),
        }
    )
    for soc in cfg["energy"]["continuation_soc_sensitivity"]:
        axes.append(
            {
                "axis": "soc",
                "soc": float(soc),
                "margin": float(cfg["energy"]["safety_margin_primary"]),
                "age_s": float(cfg["traffic"]["causal_max_observation_age_s"]),
            }
        )
    for m in cfg["energy"]["safety_margin_sensitivity"]:
        axes.append(
            {
                "axis": "margin",
                "soc": float(cfg["energy"]["continuation_soc_primary"]),
                "margin": float(m),
                "age_s": float(cfg["traffic"]["causal_max_observation_age_s"]),
            }
        )
    for age in cfg["traffic"]["age_sensitivity_s"]:
        axes.append(
            {
                "axis": "age",
                "soc": float(cfg["energy"]["continuation_soc_primary"]),
                "margin": float(cfg["energy"]["safety_margin_primary"]),
                "age_s": float(age),
            }
        )

    rows: list[dict[str, Any]] = []
    t0 = time.time()
    for axis in axes:
        soc = float(axis["soc"])
        b = float(axis["margin"])
        age = float(axis["age_s"])
        B = usable * max(0.0, soc - b)
        logger.info("sensitivity axis=%s soc=%.2f margin=%.2f age=%.0f B=%.3f", axis["axis"], soc, b, age, B)
        for scenario in scenarios:
            bins = load_scenario_cost_bins(scenario)
            cost = EdgeCostModel(graph, scenario_bins=bins)
            for depart_t in departures:
                snap = cost.build_snapshot(float(depart_t), max_age_s=age)

                def time_causal(eid, _snap=snap):
                    meta = graph.edges[eid]
                    tt, _, _ = _snap.travel_time(eid, meta.free_flow_time_s)
                    return tt

                def time_ff(eid):
                    return graph.edges[eid].free_flow_time_s

                def time_realized(eid, _entry=float(depart_t)):
                    tt, _, _, _ = cost._realized_tt(eid, _entry)
                    return tt if math.isfinite(tt) and tt > 0 else graph.edges[eid].free_flow_time_s

                energy_ff = _energy_fns(alpha, p_aux, graph, time_ff)
                energy_c = _energy_fns(alpha, p_aux, graph, time_causal)
                energy_r = _energy_fns(alpha, p_aux, graph, time_realized)

                for dest in dests:
                    b1_choice, _ = policy_B1(
                        graph, dest, sites, energy_of=energy_ff, budget_kwh=B, k=2, deadline_s=deadline, label_cap=label_cap
                    )
                    b3_choice, _ = policy_B3(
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

                    def real_fn(pr, _tr=time_realized, _er=energy_r, _B=B):
                        return realized_time(pr, _tr, _er, _B)

                    for policy_name, choice in [("B1", b1_choice), ("B3", b3_choice)]:
                        for k in (1, 2):
                            pred_t = choice.path.time_s if choice.path and choice.path.status == "ok" else float("inf")
                            real = real_fn(choice.path) if choice.path else None
                            real_t = real.time_s if real and real.status == "ok" else float("inf")
                            if k == 2:
                                wloss, _ = worst_single_site_loss(choice, real_fn)
                            else:
                                wloss = real_t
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
                                    "budget_kwh": B,
                                    "pred_time_s": pred_t,
                                    "realized_time_s": real_t,
                                    "worst_single_site_loss_s": wloss,
                                    "T_k_pred_s": choice.T_k_s,
                                    "status": choice.path.status if choice.path else "missing",
                                    "energy_binding": bool(
                                        choice.path
                                        and choice.path.status == "ok"
                                        and math.isfinite(choice.path.energy_kwh)
                                        and choice.path.energy_kwh > 0.95 * B
                                    ),
                                }
                            )

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)

    # Summaries: SOC saturation (fraction finite T2), age effect on B3−B1 delta
    soc_rows = []
    for soc, g in df[(df["axis"].isin(["primary", "soc"])) & (df["policy"] == "B3") & (df["k"] == 2)].groupby("soc"):
        finite = np.isfinite(g["T_k_pred_s"].replace([np.inf, -np.inf], np.nan))
        soc_rows.append(
            {
                "soc": float(soc),
                "frac_finite_T2": float(finite.mean()) if len(g) else 0.0,
                "median_T2_s": float(g.loc[finite, "T_k_pred_s"].median()) if finite.any() else float("nan"),
                "frac_energy_binding": float(g["energy_binding"].mean()) if len(g) else 0.0,
                "n": int(len(g)),
            }
        )

    age_rows = []
    for age, g in df[(df["axis"].isin(["primary", "age"])) & (df["k"] == 2)].groupby("age_s"):
        deltas = []
        for (dest, sc, dep), gg in g.groupby(["dest_edge", "scenario", "departure_s"]):
            b1 = gg[gg["policy"] == "B1"]
            b3 = gg[gg["policy"] == "B3"]
            if b1.empty or b3.empty:
                continue
            t1 = float(b1.iloc[0]["worst_single_site_loss_s"])
            t3 = float(b3.iloc[0]["worst_single_site_loss_s"])
            if math.isfinite(t1) and math.isfinite(t3):
                deltas.append(t1 - t3)
        age_rows.append(
            {
                "age_s": float(age),
                "median_B1_minus_B3_worstloss_s": float(np.median(deltas)) if deltas else float("nan"),
                "n_paired": len(deltas),
            }
        )

    summary = {
        "status": "ok",
        "elapsed_s": time.time() - t0,
        "n_destinations": len(dests),
        "n_rows": int(len(df)),
        "axes": axes,
        "soc_saturation": soc_rows,
        "age_decision_value": age_rows,
        "note": (
            f"Controlled sensitivity on first {len(dests)} destinations only; "
            "primary gates remain those from full 45-dest cohort."
        ),
        "csv": str(out_csv),
    }
    atomic_write_json(summary_path, summary)
    return summary
