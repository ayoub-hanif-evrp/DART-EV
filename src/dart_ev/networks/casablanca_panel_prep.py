"""Prepare bounded realistic Casablanca panels from machine-local archives (14R-H1).

Does not launch city-scale experiments. Does not download. Measures neighborhood
sizes and proposes progressive legal-turn depths for later authorization.
"""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.networks.casablanca_local import (
    load_topology,
    neighborhood,
    resolve_casablanca_network_json,
)


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "v2" / "step_14rh1" / "casablanca_panel_prep.json"


def propose_panel(*, depths=(1, 2, 3), max_proposals=12) -> dict:
    path = resolve_casablanca_network_json()
    if path is None:
        return {
            "status": "SKIPPED",
            "reason": "no local Casablanca network.json; no download performed",
            "proposals": [],
        }
    topology = load_topology(path)
    stations = list(topology.get("stations") or [])
    roads = topology.get("roads") or {}
    proposals = []
    # Prefer charging-edge roots; then a few diverse origins.
    roots = []
    for st in stations:
        edge = st.get("edge")
        if edge and edge in roads and edge not in roots:
            roots.append(edge)
    # Add a few additional origins from topology if present.
    for origin in (topology.get("origins") or [])[:4]:
        if origin in roads and origin not in roots:
            roots.append(origin)
    if not roots and roads:
        roots = [next(iter(roads))]

    for root in roots[: max(1, max_proposals // max(1, len(depths)))]:
        for depth in depths:
            sub = neighborhood(topology, root, depth=int(depth))
            proposals.append({
                "root": root,
                "depth": int(depth),
                "n_roads_neighborhood": len(sub["roads"]),
                "n_stations_neighborhood": len(sub["stations"]),
                "station_sites": [r.get("site") for r in sub["stations"]],
                "n_roads_city": len(roads),
                "class": "CASABLANCA_NEIGHBORHOOD_PROPOSAL",
                "city_scale": False,
                "note": (
                    "Proposal only. Preserve physical battery/reserve/energy/"
                    "forecast semantics on authorized runs. Not launched in 14R-H1."
                ),
            })

    report = {
        "status": "PREPARED",
        "network_path": str(path),
        "n_roads_city": len(roads),
        "n_stations_city": len(stations),
        "n_proposals": len(proposals),
        "proposals": proposals,
        "smoke_depth1_roads": (
            proposals[0]["n_roads_neighborhood"] if proposals else None
        ),
        "disclosure": (
            "Depth-1 neighborhoods may remain tiny (e.g. 3 roads). Progressive "
            "depths are proposals for later budget authorization — not executed."
        ),
        "downloads": False,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(propose_panel(), indent=2))
