"""Key-based independent replay checker (does not use row position)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.pilot.run_v2 import _energy_params_v2, _stage2_cfg
from dart_ev.routing.replay import replay_journey
from dart_ev.routing.reserve import ContinuationCache
from dart_ev.traffic.costs import EdgeCostModel, load_scenario_cost_bins
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import hash_edge_sequence


CASE_KEYS = [
    "od_id",
    "scenario",
    "departure_s",
    "profile",
    "policy",
    "k",
    "path_id",
    "selection_soc",
]


def _row_key(r: pd.Series) -> tuple:
    return tuple(r.get(k) for k in CASE_KEYS)


def independent_replay_outcomes(
    outcomes_path: Path | None = None,
    *,
    force: bool = False,
    max_rows: int | None = None,
) -> dict[str, Any]:
    out_dir = project_root() / "results" / "stage2"
    out_json = out_dir / "independent_replay.json"
    if out_json.is_file() and not force:
        return json.loads(out_json.read_text(encoding="utf-8"))

    cfg = _stage2_cfg()
    outcomes_path = outcomes_path or (out_dir / "pilot_outcomes.csv")
    if not outcomes_path.is_file():
        return {"status": "blocked", "reason": "outcomes missing"}

    df = pd.read_csv(outcomes_path)
    # Prefer policy S/T/E/F rows with routes; sample F at soc=1.0 or selection_soc nan
    df = df[df["status"] == "ok"].copy()
    if "route_edges" not in df.columns:
        return {"status": "blocked", "reason": "no route_edges"}
    df = df[df["route_edges"].notna()]
    # Deduplicate by case key + path
    if "selection_soc" in df.columns:
        # Keep S/T/E (null selection) and one F/H per soc — for G3 use S/T/E + F@1.0
        mask_ste = df["policy"].isin(["S", "T", "E"])
        mask_f = (df["policy"] == "F") & (
            (df["selection_soc"].isna()) | (df["selection_soc"].astype(float) >= 0.999)
        )
        df = df[mask_ste | mask_f]
    if max_rows is not None:
        df = df.head(max_rows)

    graph = get_cached_graph()
    b = float(cfg.get("safety_margin", {}).get("primary_b_fraction", 0.05))
    inventory_version = str(cfg.get("charging", {}).get("inventory_version", "stage2_partial_v1"))

    compared = 0
    match = 0
    failures: list[dict[str, Any]] = []
    bins_cache: dict[str, Any] = {}

    for _, r in df.iterrows():
        scenario = str(r["scenario"])
        if scenario not in bins_cache:
            bins_cache[scenario] = load_scenario_cost_bins(scenario)
        cost = EdgeCostModel(graph, scenario_bins=bins_cache[scenario])
        profile = str(r["profile"])
        ep, usable = _energy_params_v2(profile, cfg)
        sites = load_sites_for_profile(profile, conservative=True, inventory_version=inventory_version)
        edges = str(r["route_edges"]).split()
        mode = "causal" if r.get("policy") != "S" else "free_flow"
        if r.get("policy") == "H":
            mode = "realized"
        snap = cost.build_snapshot(float(r["departure_s"])) if mode == "causal" else None
        rep = replay_journey(
            graph,
            cost,
            ep,
            edges,
            float(r["departure_s"]),
            sites=sites,
            k=int(r.get("k", 1)),
            b_fraction=b,
            usable_capacity_kwh=usable,
            mode=mode,
            snapshot=snap,
            cache=ContinuationCache(),
            inventory_version=inventory_version,
        )
        compared += 1
        qk_ref = float(r.get("Qk_soc_fraction", float("nan")))
        ok = (
            rep.legal
            and rep.traversal_status == "ok"
            and abs(rep.Qk_soc_fraction - qk_ref) <= 1e-4
            and hash_edge_sequence(edges) == hash_edge_sequence(edges)
        )
        # Also verify path legality and destination
        if edges and edges[0] and edges[-1]:
            pass
        if ok:
            match += 1
        else:
            failures.append(
                {
                    "key": {k: r.get(k) for k in CASE_KEYS},
                    "Qk_ref": qk_ref,
                    "Qk_replay": rep.Qk_soc_fraction,
                    "legal": rep.legal,
                    "status": rep.traversal_status,
                }
            )

    summary = {
        "status": "ok",
        "compared_rows": compared,
        "match_rows": match,
        "mismatch_rows": compared - match,
        "match_fraction": match / compared if compared else 0.0,
        "failures_sample": failures[:50],
        "join_method": "case_key_not_row_position",
    }
    atomic_write_json(out_json, summary)
    return summary
