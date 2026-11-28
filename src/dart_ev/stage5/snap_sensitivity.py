"""Type2 site snap audit and modeled T1/T2 sensitivity (Prompt 05 §4.5)."""
from __future__ import annotations

import json
import logging
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import sumolib

from dart_ev.accessibility.rcsp import minimum_energy_path, order_statistic_Tk, unconstrained_fastest_path
from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.energy.model import EnergyParams
from dart_ev.network.coords import lonlat_to_sumo
from dart_ev.network.graph import get_cached_graph, load_net_path, snap_xy_to_edge
from dart_ev.paths import datasets_dir, project_root
from dart_ev.stage5.cost_bins import background_paths, load_stage5_cost_model
from dart_ev.stage5.critical_soc import _resolve_background_phase, _time_fn_for_estimator
from dart_ev.stage5.estimators import F5Field
from dart_ev.stage5.horizon import load_stage5_config
from dart_ev.stage5.vehroute_parse import BackgroundTraversalIndex
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

MAPPING_TOLERANCE_M = 50.0
MAX_ALT_SNAPS = 2
DEPARTURE_S = 1500
EVAL_ESTIMATORS = ("F1", "F5", "F6")
DEADLINES_MIN = (5, 10, 15, 20, 30)


def _point_seg_projection(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> tuple[float, float]:
    dx, dy = x2 - x1, y2 - y1
    seg_len2 = dx * dx + dy * dy
    if seg_len2 <= 1e-12:
        return math.hypot(px - x1, py - y1), 0.0
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len2))
    projx = x1 + t * dx
    projy = y1 + t * dy
    return math.hypot(px - projx, py - projy), t * math.sqrt(seg_len2)


def _candidate_edges_near_latlon(
    graph,
    net: sumolib.net.Net,
    lat: float,
    lon: float,
    radius_m: float,
) -> list[tuple[str, float, float]]:
    xy = lonlat_to_sumo(net, lon, lat)
    px, py = xy.x, xy.y
    hits: list[tuple[str, float, float]] = []
    for eid, meta in graph.edges.items():
        if len(meta.coords) < 2:
            continue
        if meta.coords:
            xs = [c[0] for c in meta.coords]
            ys = [c[1] for c in meta.coords]
            if max(xs) < px - radius_m or min(xs) > px + radius_m:
                continue
            if max(ys) < py - radius_m or min(ys) > py + radius_m:
                continue
        acc = 0.0
        best_d = float("inf")
        best_pos = 0.0
        for i in range(len(meta.coords) - 1):
            x1, y1 = meta.coords[i]
            x2, y2 = meta.coords[i + 1]
            d, along = _point_seg_projection(px, py, x1, y1, x2, y2)
            pos_m = acc + along
            if d < best_d:
                best_d = d
                best_pos = pos_m
            acc += math.hypot(x2 - x1, y2 - y1)
        if best_d <= radius_m:
            hits.append((eid, best_d, best_pos))
    hits.sort(key=lambda x: (x[1], x[0]))
    return hits


def _audit_site_snap_candidates(*, force: bool = False) -> pd.DataFrame:
    root = project_root()
    out = root / "results" / "stage5" / "site_snap_candidates.csv"
    if out.is_file() and not force:
        return pd.read_csv(out)

    snap_df = pd.read_csv(datasets_dir() / "charging_stations" / "processed" / "sites_primary_snapped.csv")
    snap_df = snap_df[snap_df["snap_status"] == "ok"]
    freeze = json.loads((root / "results" / "stage5" / "freeze.json").read_text(encoding="utf-8"))
    site_ids = set(freeze.get("site_ids", []))
    snap_df = snap_df[snap_df["canonical_id"].isin(site_ids)]

    net = sumolib.net.readNet(str(load_net_path()))
    graph = get_cached_graph()
    rows: list[dict[str, Any]] = []

    for _, site in snap_df.iterrows():
        sid = str(site["canonical_id"])
        lat = float(site["latitude"])
        lon = float(site["longitude"])
        primary_edge = str(site["snapped_edge"])
        unc = float(site.get("coord_uncertainty_m") or 120.0)
        search_r = unc + MAPPING_TOLERANCE_M
        urls = str(site.get("source_urls") or "")
        provenance = str(site.get("coord_provenance") or "")
        retrieved = str(site.get("retrieved_utc") or "")

        cands = _candidate_edges_near_latlon(graph, net, lat, lon, search_r)
        alts: list[tuple[str, float]] = []
        for eid, dist, _pos in cands:
            if eid == primary_edge:
                continue
            if eid in {a[0] for a in alts}:
                continue
            alts.append((eid, dist))
            if len(alts) >= MAX_ALT_SNAPS:
                break

        rows.append(
            {
                "site_id": sid,
                "name": site.get("name"),
                "latitude": lat,
                "longitude": lon,
                "primary_edge": primary_edge,
                "primary_snap_distance_m": float(site.get("snap_distance_m") or 0.0),
                "coord_uncertainty_m": unc,
                "search_radius_m": search_r,
                "source_urls": urls,
                "coord_provenance": provenance,
                "retrieved_utc": retrieved,
                "verification_status": "directory_listed_not_field_verified",
                "n_candidates_in_radius": len(cands),
                "n_alternative_snaps_selected": len(alts),
                "alternative_edges": "|".join(e for e, _ in alts),
                "alternative_distances_m": "|".join(f"{d:.2f}" for _, d in alts),
                "no_alternative_reason": "" if alts else "no_distinct_passenger_edge_within_radius",
                "microscopic_replay": "not_run",
            }
        )

    df = pd.DataFrame(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def _energy_factory(graph, alpha: float, p_aux: float, time_of: Callable[[str], float]):
    ep = EnergyParams(alpha, p_aux)

    def energy_of(eid: str) -> float:
        return ep.edge_energy_kwh(graph.edges[eid].length_m, time_of(eid))

    return energy_of


def _site_panel(sites: list[dict], override: dict[str, str] | None) -> list[dict]:
    if not override:
        return sites
    out = []
    for s in sites:
        sid = str(s["canonical_id"])
        copy = dict(s)
        if sid in override:
            copy["snapped_edge"] = override[sid]
        out.append(copy)
    return out


def _evaluate_case(
    graph,
    dest: str,
    sites: list[dict],
    time_of: Callable[[str], float],
    energy_of,
    capacity: float,
    b_frac: float,
) -> dict[str, float]:
    times: dict[str, float] = {}
    soc_fast: list[float] = []
    soc_min: list[float] = []
    for s in sites:
        sid = str(s["canonical_id"])
        se = str(s.get("snapped_edge") or "")
        if not se or se not in graph.edges:
            times[sid] = float("inf")
            continue
        pf = unconstrained_fastest_path(graph, dest, se, time_of=time_of, energy_of=energy_of)
        pm = minimum_energy_path(graph, dest, se, energy_of=energy_of, time_of=time_of)
        times[sid] = pf.time_s if pf.status == "ok" else float("inf")
        if pf.status == "ok" and math.isfinite(pf.energy_kwh):
            soc_fast.append(b_frac + pf.energy_kwh / capacity)
        if pm.status == "ok" and math.isfinite(pm.energy_kwh):
            soc_min.append(b_frac + pm.energy_kwh / capacity)
    finite_times = sorted(t for t in times.values() if math.isfinite(t))
    n_at = {d: sum(1 for t in finite_times if t <= d * 60) for d in DEADLINES_MIN}
    return {
        "T1_s": order_statistic_Tk(times, 1),
        "T2_s": order_statistic_Tk(times, 2),
        "soc_fast_k1": min(soc_fast) if soc_fast else float("nan"),
        "soc_min_k1": min(soc_min) if soc_min else float("nan"),
        **{f"N_at_{d}min": n_at[d] for d in DEADLINES_MIN},
        "n_finite_sites": len(finite_times),
    }


def run_snap_sensitivity(*, seed: int = 20261201, force: bool = False) -> dict[str, Any]:
    root = project_root()
    cases_csv = root / "results" / "stage5" / "snap_sensitivity_cases.csv"
    summary_path = root / "results" / "stage5" / "snap_sensitivity_summary.json"
    if cases_csv.is_file() and summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    cfg = load_stage5_config()
    freeze = json.loads((root / "results" / "stage5" / "freeze.json").read_text(encoding="utf-8"))
    dests = list(freeze["primary_destinations"])
    scenarios = list(cfg["split"]["scenarios"])

    candidates = _audit_site_snap_candidates(force=force)
    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"],
        conservative=True,
        inventory_version=cfg["inventory"]["version"],
    )

    f5_path = root / "results" / "stage5" / "training" / "f5_field" / "f5_field.json"
    f5 = F5Field.load(f5_path)
    f6_lambda = float(cfg["estimators"]["F6_default_lambda_veh_s"])
    f6_theta = float(cfg["estimators"]["F6_default_theta_s"])

    graph = get_cached_graph()
    alpha = float(cfg["energy"]["alpha_kwh_per_km"])
    p_aux = float(cfg["energy"]["p_aux_kw"])
    capacity = float(cfg["vehicle"]["usable_capacity_kwh"])
    b_frac = float(cfg["vehicle"]["continuation_soc"]) + float(cfg["vehicle"]["safety_margin"])

    rows: list[dict[str, Any]] = []
    t_start = time.time()

    for scenario in scenarios:
        bg = _resolve_background_phase(seed, scenario)
        if bg is None:
            continue
        phase, bg_seed = bg
        cost = load_stage5_cost_model(graph, phase, bg_seed, scenario, cfg=cfg)
        bp = background_paths(phase, bg_seed, scenario)
        trav = BackgroundTraversalIndex.from_vehroute(bp["vehroute"]) if bp["vehroute"].is_file() else None
        t0 = float(DEPARTURE_S)

        for dest in dests:
            for est in EVAL_ESTIMATORS:
                time_of = _time_fn_for_estimator(
                    est,
                    graph=graph,
                    cost=cost,
                    f5=f5,
                    scenario=scenario,
                    t0=t0,
                    cfg=cfg,
                    trav_idx=trav,
                    f6_lambda=f6_lambda,
                    f6_theta=f6_theta,
                )
                energy_of = _energy_factory(graph, alpha, p_aux, time_of)
                baseline = _evaluate_case(graph, dest, sites, time_of, energy_of, capacity, b_frac)
                rows.append(
                    {
                        "dest_edge": dest,
                        "scenario": scenario,
                        "departure_s": DEPARTURE_S,
                        "seed": seed,
                        "estimator": est,
                        "snap_variant": "baseline",
                        "perturbed_site_id": "",
                        "perturbed_edge": "",
                        **baseline,
                        "delta_T1_s": 0.0,
                        "delta_T2_s": 0.0,
                    }
                )

                for _, cand in candidates.iterrows():
                    sid = str(cand["site_id"])
                    alt_edges = [e for e in str(cand.get("alternative_edges") or "").split("|") if e]
                    for alt_i, alt_edge in enumerate(alt_edges[:MAX_ALT_SNAPS]):
                        override = {sid: alt_edge}
                        panel = _site_panel(sites, override)
                        alt = _evaluate_case(graph, dest, panel, time_of, energy_of, capacity, b_frac)
                        rows.append(
                            {
                                "dest_edge": dest,
                                "scenario": scenario,
                                "departure_s": DEPARTURE_S,
                                "seed": seed,
                                "estimator": est,
                                "snap_variant": f"alt_{alt_i + 1}",
                                "perturbed_site_id": sid,
                                "perturbed_edge": alt_edge,
                                "alternative_distance_m": float(
                                    str(cand.get("alternative_distances_m") or "nan").split("|")[alt_i]
                                )
                                if alt_i
                                < len(str(cand.get("alternative_distances_m") or "").split("|"))
                                else float("nan"),
                                **alt,
                                "delta_T1_s": alt["T1_s"] - baseline["T1_s"]
                                if math.isfinite(alt["T1_s"]) and math.isfinite(baseline["T1_s"])
                                else float("nan"),
                                "delta_T2_s": alt["T2_s"] - baseline["T2_s"]
                                if math.isfinite(alt["T2_s"]) and math.isfinite(baseline["T2_s"])
                                else float("nan"),
                            }
                        )

    df = pd.DataFrame(rows)
    df.to_csv(cases_csv, index=False)

    base = df[df["snap_variant"] == "baseline"]
    alt = df[df["snap_variant"] != "baseline"]
    summary = {
        "status": "ok",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_s": round(time.time() - t_start, 2),
        "seed": seed,
        "departure_s": DEPARTURE_S,
        "n_destinations": len(dests),
        "n_scenarios": len(scenarios),
        "estimators": list(EVAL_ESTIMATORS),
        "n_cases": int(len(df)),
        "n_baseline_rows": int(len(base)),
        "n_alternative_rows": int(len(alt)),
        "site_snap_candidates": str((root / "results" / "stage5" / "site_snap_candidates.csv").relative_to(root)),
        "microscopic_replay": "not_run",
        "microscopic_note": "Paired microscopic replay on 6 geographic cases optional per Prompt 05; not executed in this run.",
        "median_abs_delta_T1_s_by_estimator": {
            est: float(alt[alt["estimator"] == est]["delta_T1_s"].abs().median())
            if not alt[alt["estimator"] == est].empty
            else None
            for est in EVAL_ESTIMATORS
        },
        "median_abs_delta_T2_s_by_estimator": {
            est: float(alt[alt["estimator"] == est]["delta_T2_s"].abs().median())
            if not alt[alt["estimator"] == est].empty
            else None
            for est in EVAL_ESTIMATORS
        },
        "max_abs_delta_T2_s": float(alt["delta_T2_s"].abs().max()) if not alt.empty else None,
        "outputs": {
            "cases_csv": str(cases_csv.relative_to(root)),
            "summary_json": str(summary_path.relative_to(root)),
        },
    }
    atomic_write_json(summary_path, summary)
    return summary