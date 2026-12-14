"""Bounded InTAS Ingolstadt integration for algorithmic generalization (Phase 2).

GPL-3.0 upstream remains outside the git tree under LOCALAPPDATA archives.
This module builds a compact topology JSON suitable for OnlineFootprint-style
experiments with transparent free-flow energy assumptions (not Casablanca fit).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_INTAS = Path(os.environ.get("LOCALAPPDATA", "")) / "DART-EV-archives" / "intas-ingolstadt"
OUT_DIR = ROOT / "datasets" / "intas_ingolstadt"
PROVENANCE = OUT_DIR / "PROVENANCE.md"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def locate_net(root: Path | None = None) -> Path:
    root = Path(root or DEFAULT_INTAS)
    cand = root / "scenario" / "ingolstadt.net.xml"
    if not cand.is_file():
        raise FileNotFoundError(f"InTAS net not found at {cand}")
    return cand


def build_topology_from_sumo(
    net_path: Path,
    *,
    max_edges: int = 400,
    seed: int = 72014099,
    n_stations: int = 8,
    n_origins: int = 8,
) -> dict:
    """Extract a bounded passenger subgraph + synthetic station placements.

    Energy: distance × constant Wh/m under free-flow speeds from the net.
    Not a transfer of Casablanca calibration.
    """
    import random

    import sumolib

    net = sumolib.net.readNet(str(net_path))
    edges = [e for e in net.getEdges() if e.allows("passenger") and e.getLength() > 15.0]
    edges = sorted(edges, key=lambda e: e.getID())
    rng = random.Random(seed)
    # Seed BFS from a central-ish edge
    start = edges[len(edges) // 3]
    keep = []
    seen = {start.getID()}
    queue = [start]
    while queue and len(keep) < max_edges:
        e = queue.pop(0)
        keep.append(e)
        for out in e.getOutgoing().keys():
            if out.getID() not in seen and out.allows("passenger"):
                seen.add(out.getID())
                queue.append(out)
    keep_ids = {e.getID() for e in keep}
    roads = {}
    turns = {}
    bounds = [1e9, 1e9, -1e9, -1e9]
    for e in keep:
        shape = e.getShape() or [(0.0, 0.0), (e.getLength(), 0.0)]
        xs = [p[0] for p in shape]
        ys = [p[1] for p in shape]
        bounds[0] = min(bounds[0], min(xs))
        bounds[1] = min(bounds[1], min(ys))
        bounds[2] = max(bounds[2], max(xs))
        bounds[3] = max(bounds[3], max(ys))
        speed = max(1.0, float(e.getSpeed()))
        # Casablanca-compatible road row: length_m, speed_mps, shape, meta
        roads[e.getID()] = [
            float(e.getLength()),
            speed,
            [(float(x), float(y)) for x, y in shape],
            {"source": "intas_net"},
        ]
        turns[e.getID()] = {}
        for child, cons in e.getOutgoing().items():
            if child.getID() not in keep_ids:
                continue
            # connector delay proxy
            turns[e.getID()][child.getID()] = (0, 1.0, "legal")
    # Stations: pick long edges as physical sites (synthetic inventory for algo test)
    long_edges = sorted(keep, key=lambda e: -e.getLength())
    stations = []
    for i, e in enumerate(long_edges[:n_stations]):
        stations.append({
            "edge": e.getID(),
            "site": 9000 + i,
            "arrival_pos_m": min(5.0, e.getLength() * 0.5),
            "inventory": "synthetic_placement_for_algorithmic_test",
            "not_live_charger": True,
        })
    origin_pool = [e.getID() for e in keep if e.getID() not in {s["edge"] for s in stations}]
    rng.shuffle(origin_pool)
    origins = origin_pool[:n_origins]
    # Corridors: two disjoint edge bundles for restrictions
    mid = len(keep) // 2
    corridors = {
        "I1": {"edges": [e.getID() for e in keep[mid:mid + 12]], "on": 0, "off": 0, "speed": 1.0},
        "I2": {"edges": [e.getID() for e in keep[mid + 20:mid + 32]], "on": 0, "off": 0, "speed": 1.0},
    }
    return {
        "class": "INTAS_BOUNDED_SUBGRAPH",
        "network_id": "intas_ingolstadt_bounded_v1",
        "roads": roads,
        "turns": turns,
        "stations": stations,
        "origins": origins,
        "corridors": corridors,
        "bounds": bounds,
        "assumptions": {
            "traffic": "transparent_free_flow_plus_scheduled_restriction_events",
            "energy": "distance_times_constant_not_casablanca_fit",
            "calibration_transfer": False,
            "purpose": "algorithmic_generalization",
        },
    }


def write_integration(root: Path | None = None) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    net = locate_net(root)
    commit_file = net.parents[1] / ".git" / "HEAD"
    git_commit = None
    try:
        import subprocess
        git_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(net.parents[1])
        ).decode().strip()
    except Exception:
        git_commit = None
    topo = build_topology_from_sumo(net)
    topo_path = OUT_DIR / "topology_bounded.json"
    topo_path.write_text(json.dumps(topo, indent=2) + "\n", encoding="utf-8")
    prov = {
        "source": "https://github.com/silaslobo/InTAS",
        "license": "GPL-3.0",
        "zenodo": "https://doi.org/10.5281/zenodo.5176024",
        "local_path": str(net),
        "net_sha256": _sha(net),
        "git_commit": git_commit,
        "topology_path": str(topo_path.relative_to(ROOT)).replace("\\", "/"),
        "topology_sha256": _sha(topo_path),
        "redistribution": (
            "Upstream net.xml is NOT copied into the public git tree; only a derived "
            "bounded topology JSON for experiments is stored. GPL notices preserved in PROVENANCE."
        ),
        "charging_inventory": (
            "Synthetic physical-site placements on long edges for algorithmic tests; "
            "not Bundesnetzagentur live registry and not field-validated chargers."
        ),
    }
    (OUT_DIR / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    PROVENANCE.write_text(
        "# InTAS Ingolstadt — provenance\n\n"
        f"- Upstream: {prov['source']} (GPL-3.0)\n"
        f"- Local commit: `{git_commit}`\n"
        f"- Net SHA-256: `{prov['net_sha256']}`\n"
        f"- Derived topology: `{prov['topology_path']}`\n"
        "- Purpose: algorithmic generalization only; no Casablanca calibration transfer.\n"
        "- Charging sites: synthetic placements on selected edges for index tests.\n",
        encoding="utf-8",
    )
    return prov


if __name__ == "__main__":
    print(json.dumps(write_integration(), indent=2))
