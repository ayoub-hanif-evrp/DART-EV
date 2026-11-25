"""Reproducible OD sampling (seed 20261125)."""
from __future__ import annotations

import hashlib
import json
import random
from typing import Any

import networkx as nx
import pandas as pd
import yaml

from dart_ev.data.traffic_workbook import parse_coordinate_points
from dart_ev.network.coords import lonlat_to_sumo
from dart_ev.network.graph import get_cached_graph, load_net_path, snap_xy_to_edge
from dart_ev.paths import config_path, results_dir
from dart_ev.util.atomic_io import atomic_write_json


def _edge_dist_m(graph, origin: str, dest: str) -> float:
    try:
        path = nx.shortest_path(
            graph.nx_digraph,
            origin,
            dest,
            weight=lambda u, v, d: graph.edges[v].length_m,
        )
        return float(sum(graph.edges[e].length_m for e in path))
    except nx.NetworkXNoPath:
        return float("inf")


def _od_id_hash(od_id: str, prefix: str = "") -> str:
    return hashlib.sha256(f"{prefix}:{od_id}".encode()).hexdigest()[:16]


def sample_od_pairs(force: bool = False) -> dict[str, Any]:
    out_path = results_dir() / "pilot_od_sample.json"
    if out_path.is_file() and not force:
        return json.loads(out_path.read_text(encoding="utf-8"))

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    seed = int(cfg.get("seed", 20261125))
    target = int(cfg.get("sampling", {}).get("target_od_pairs", 100))
    minimum = int(cfg.get("sampling", {}).get("minimum_od_pairs", 60))
    holdout_frac = float(cfg.get("sampling", {}).get("holdout_fraction", 0.2))
    holdout_prefix = cfg.get("sampling", {}).get("holdout_hash_prefix", "holdout_v1")
    screen_m = float(cfg.get("network", {}).get("snap_screen_meters", 100))

    import sumolib

    net = sumolib.net.readNet(str(load_net_path()))
    graph = get_cached_graph()
    xmin, ymin, xmax, ymax = net.getBoundary()

    # Snap unique workbook points once (Table 0 has 110 points).
    points = parse_coordinate_points()
    snapped: list[dict[str, Any]] = []
    point_excl = 0
    if not points.empty:
        for _, row in points.iterrows():
            try:
                lat = float(row["latitude"])
                lon = float(row["longitude"])
                pid = str(row.get("index", row.name))
            except (TypeError, ValueError, KeyError):
                point_excl += 1
                continue
            xy = lonlat_to_sumo(net, lon, lat)
            if not (xmin <= xy.x <= xmax and ymin <= xy.y <= ymax):
                point_excl += 1
                continue
            snap = snap_xy_to_edge(graph, xy.x, xy.y, screen_m=screen_m)
            if snap is None or snap.rejected:
                point_excl += 1
                continue
            snapped.append({"pid": pid, "edge": snap.edge_id, "lat": lat, "lon": lon})

    eligible: list[dict[str, Any]] = []
    excluded_count = 0
    rng = random.Random(seed)

    # Build directed pairs from snapped points; pre-filter by euclidean then verify path.
    for i, a in enumerate(snapped):
        for j, b in enumerate(snapped):
            if i == j:
                continue
            # Cheap distance screen in SUMO XY via edge midpoints approx using lat/lon
            dlat = (a["lat"] - b["lat"]) * 111_000
            dlon = (a["lon"] - b["lon"]) * 111_000 * 0.84
            euc = (dlat * dlat + dlon * dlon) ** 0.5
            if euc < 500 or euc > 12_000:
                excluded_count += 1
                continue
            dist = _edge_dist_m(graph, a["edge"], b["edge"])
            if not (dist < float("inf")):
                excluded_count += 1
                continue
            eligible.append(
                {
                    "od_id": f"wb_{a['pid']}_{b['pid']}",
                    "source": "workbook_table0",
                    "origin_edge": a["edge"],
                    "dest_edge": b["edge"],
                    "free_flow_distance_m": dist,
                    "origin_lat": a["lat"],
                    "origin_lon": a["lon"],
                    "dest_lat": b["lat"],
                    "dest_lon": b["lon"],
                }
            )

    # Supplement from SUMO graph if fewer than minimum
    if len(eligible) < minimum:
        nodes = list(graph.nx_digraph.nodes())
        attempts = 0
        while len(eligible) < target and attempts < target * 50:
            attempts += 1
            o, d = rng.sample(nodes, 2)
            dist = _edge_dist_m(graph, o, d)
            if 500 <= dist <= 12_000:
                eligible.append(
                    {
                        "od_id": f"sumo_supplement_{len(eligible)}",
                        "source": "sumo_graph_supplement",
                        "origin_edge": o,
                        "dest_edge": d,
                        "free_flow_distance_m": dist,
                    }
                )

    # Stratify by distance terciles then sample target
    eligible.sort(key=lambda x: x["free_flow_distance_m"])
    if not eligible:
        payload = {
            "seed": seed,
            "target": target,
            "selected_count": 0,
            "eligible_count": 0,
            "excluded_count": excluded_count,
            "snapped_points": len(snapped),
            "point_excluded": point_excl,
            "development": [],
            "holdout": [],
            "status": "empty",
        }
        atomic_write_json(out_path, payload)
        return payload

    terc = max(1, len(eligible) // 3)
    strata = [eligible[:terc], eligible[terc : 2 * terc], eligible[2 * terc :]]
    selected: list[dict[str, Any]] = []
    per = max(1, target // 3)
    for stratum in strata:
        pool = stratum.copy()
        rng.shuffle(pool)
        selected.extend(pool[:per])
    # Top up
    leftover = [e for e in eligible if e not in selected]
    rng.shuffle(leftover)
    while len(selected) < min(target, len(eligible)) and leftover:
        selected.append(leftover.pop())
    selected = selected[: max(minimum, min(target, len(eligible)))]

    holdout = []
    development = []
    for item in selected:
        h = _od_id_hash(item["od_id"], holdout_prefix)
        if int(h[:2], 16) / 255.0 < holdout_frac:
            holdout.append({**item, "holdout": True})
        else:
            development.append({**item, "holdout": False})

    payload = {
        "seed": seed,
        "target": target,
        "selected_count": len(selected),
        "eligible_count": len(eligible),
        "excluded_count": excluded_count,
        "snapped_points": len(snapped),
        "point_excluded": point_excl,
        "development": development,
        "holdout": holdout,
        "status": "ok",
    }
    atomic_write_json(out_path, payload)
    pd.DataFrame(development + holdout).to_csv(results_dir() / "pilot_od_sample.csv", index=False)
    return payload
