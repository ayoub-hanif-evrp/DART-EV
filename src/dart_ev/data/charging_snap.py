"""Snap charging sites to legal passenger edges (100 m screen)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.network.coords import lonlat_to_sumo
from dart_ev.network.graph import get_cached_graph, load_net_path, snap_xy_to_edge
from dart_ev.paths import config_path, datasets_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def snap_primary_sites(force: bool = False) -> dict[str, Any]:
    import sumolib

    proc = datasets_dir() / "charging_stations" / "processed"
    primary = proc / "sites_primary.csv"
    out = proc / "sites_primary_snapped.csv"
    marker = proc / "sites_snapped.complete.json"

    if marker.is_file() and out.is_file() and not force:
        return {"status": "ok", "cached": True, "path": str(out)}

    if not primary.is_file():
        return {"status": "missing", "reason": "sites_primary.csv not found"}

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    screen_m = float(cfg.get("network", {}).get("snap_screen_meters", 100))
    net = sumolib.net.readNet(str(load_net_path()))
    graph = get_cached_graph()
    df = pd.read_csv(primary)
    snapped_edges: list[str | None] = []
    snap_dists: list[float | None] = []
    snap_flags: list[str] = []

    for _, row in df.iterrows():
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
        except (TypeError, ValueError):
            snapped_edges.append(None)
            snap_dists.append(None)
            snap_flags.append("missing_coordinates")
            continue
        xy = lonlat_to_sumo(net, lon, lat)
        snap = snap_xy_to_edge(graph, xy.x, xy.y, screen_m=screen_m)
        if snap is None or snap.rejected:
            snapped_edges.append(None)
            snap_dists.append(snap.distance_m if snap else None)
            snap_flags.append(snap.reason if snap else "no_edge")
        else:
            snapped_edges.append(snap.edge_id)
            snap_dists.append(snap.distance_m)
            snap_flags.append("ok")

    df["snapped_edge"] = snapped_edges
    df["snap_distance_m"] = snap_dists
    df["snap_status"] = snap_flags
    df.to_csv(out, index=False)
    summary = {
        "status": "ok",
        "path": str(out),
        "ok_count": int((df["snap_status"] == "ok").sum()),
        "total": int(len(df)),
        "screen_m": screen_m,
    }
    atomic_write_json(marker, summary)
    return summary