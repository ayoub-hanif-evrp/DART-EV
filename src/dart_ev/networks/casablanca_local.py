"""Resolve existing Casablanca inputs without downloading (STEP 14R-F).

Looks up ``DART_EV_TEST_NETWORK_JSON`` and then the machine-local realism
archive recorded in ``configs/release.yaml``. Does not copy, fetch, or rewrite
those files.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def resolve_casablanca_network_json() -> Path | None:
    """Return a local network.json path, or None if neither location exists."""
    env = os.environ.get("DART_EV_TEST_NETWORK_JSON")
    if env:
        path = Path(env)
        if path.is_file():
            return path
    release = yaml.safe_load((ROOT / "configs" / "release.yaml").read_text(encoding="utf-8"))
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return None
    candidate = Path(local) / release["archive"] / "network.json"
    if candidate.is_file():
        return candidate
    return None


def load_topology(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def neighborhood(topology: dict, root: str, *, depth: int = 2) -> dict:
    """Induced turn-neighborhood. Not the city graph."""
    keep = {root}
    frontier = [root]
    for _ in range(depth):
        nxt = []
        for edge in frontier:
            for child in topology.get("turns", {}).get(edge, {}):
                if child not in keep and child in topology["roads"]:
                    keep.add(child)
                    nxt.append(child)
        frontier = nxt
    roads = {edge: topology["roads"][edge] for edge in keep}
    turns = {
        edge: {
            child: spec
            for child, spec in topology.get("turns", {}).get(edge, {}).items()
            if child in keep
        }
        for edge in keep
    }
    stations = [
        row for row in topology.get("stations", [])
        if row.get("edge") in keep
    ]
    return {
        "roads": roads,
        "turns": turns,
        "origins": [root],
        "stations": stations,
        "class": "CASABLANCA_NEIGHBORHOOD",
        "root": root,
        "depth": depth,
    }


def bounded_implicit_smoke(topology: dict, *, root: str, depth: int = 1, horizon: int = 30, max_expansions: int = 6):
    """Implicit fine-grid query on a neighborhood. Not a city campaign."""
    from dart_ev.certified import CertifiedRequest, SolveMode, solve_model
    from dart_ev.certified.implicit_model import make_implicit_from_view
    from dart_ev.incremental import Grid
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import CostView, OnlineFootprint

    sub = neighborhood(topology, root, depth=depth)
    config = {
        "lag_s": 2, "bin_s": 2, "recent_window_s": 8, "recent_horizon_s": 2,
        "minimum_support": 1, "prior_strength": 1, "energy_ticks_per_wh": 1,
        "reserve_wh": 2, "distance_wh_per_m": 0.14,
    }
    vehicle = {
        "capacity_wh": 500, "mass_kg": 1500, "rotating_mass_kg": 32,
        "drag_coefficient": 0.3, "resistance_area_m2": 2, "rolling_coefficient": 0.01,
        "propulsion_efficiency": 0.9, "recuperation_efficiency": 0.7, "auxiliary_w": 800,
    }
    shape = {
        "boundary_mps": dict.fromkeys(sub["roads"], 6.0),
        "dwell_fraction": {},
        "insertion_s": {},
    }
    fit = {"traffic": {"rush": {}}, "motion": shape}
    field = Field(sub, config, vehicle, fit, [], "rush", 0)
    footprint = OnlineFootprint(sub)
    view = CostView(footprint, field, 1, horizon, "historical")
    grid = Grid(
        0, horizon, 1,
        round(vehicle["capacity_wh"] * config["energy_ticks_per_wh"]),
        int(config["reserve_wh"] * config["energy_ticks_per_wh"]),
    )
    model = make_implicit_from_view(view, [root], grid)
    source = model.state_id(("start:" + root, 0))
    result = solve_model(
        model,
        CertifiedRequest(source=source, k=1, mode=SolveMode.EXACT, max_expansions=max_expansions),
    )
    gen = (result.diagnostics or {}).get("generation") or {}
    return {
        "class": "CASABLANCA_NEIGHBORHOOD",
        "root": root,
        "depth": depth,
        "horizon_s": horizon,
        "max_expansions": max_expansions,
        "n_roads_city": len(topology.get("roads", {})),
        "n_roads_neighborhood": len(sub["roads"]),
        "n_stations_neighborhood": len(sub["stations"]),
        "station_sites": [row.get("site") for row in sub["stations"]],
        "status": result.status,
        "ranks": [[r.lower, r.upper] for r in result.ranks],
        "expanded_states": result.expanded_states,
        "discovered_states": gen.get("n_states_discovered"),
        "movements_evaluated": gen.get("n_movements_evaluated"),
        "units": "integer ticks with energy_ticks_per_wh=1 on a neighborhood; not the 0.1 Wh city contract",
        "note": (
            "Neighborhood smoke only. Do not cite as city-scale graph reduction "
            "or geographic generalization beyond this Casablanca subset."
        ),
    }
