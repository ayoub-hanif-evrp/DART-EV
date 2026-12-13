"""Author-owned synthetic external network (STEP 13 second network).

This is a DIMACS-style temporal/energy stress topology with documented permission
(author-created). It is **not** a geographic city network and must not be cited
as Casablanca, InTAS, MoST, or field-validated charger evidence.
"""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.incremental import Arc, Graph, Grid


ROOT = Path(__file__).resolve().parents[3]
DESCRIPTOR_PATH = ROOT / "datasets" / "synthetic_external_v1" / "network.json"
NETWORK_ID = "synthetic_external_v1"


def load_synthetic_external_descriptor(path=None):
    path = Path(path or DESCRIPTOR_PATH)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if data.get("network_id") != NETWORK_ID:
        raise ValueError(f"unexpected network_id {data.get('network_id')!r}")
    if data.get("class") != "SYNTHETIC_STRESS":
        raise ValueError("descriptor must be labeled SYNTHETIC_STRESS")
    return data


def build_synthetic_external_graph(path=None):
    """Build the frozen STEP 13 synthetic external Graph from descriptor."""
    data = load_synthetic_external_descriptor(path)
    g = data["grid"]
    grid = Grid(
        int(g["issue"]),
        int(g["deadline"]),
        int(g["step"]),
        int(g["capacity"]),
        int(g["reserve"]),
    )
    states = [(str(loc), int(t)) for loc, t in data["states"]]
    arcs = [
        Arc(int(a["id"]), int(a["source"]), int(a["target"]), tuple(int(x) for x in a["samples"]))
        for a in data["arcs"]
    ]
    terminals = [(int(t["state"]), int(t["site"])) for t in data["terminals"]]
    # Enforce site IDs are physical destinations (integers here), not connector counts.
    site_ids = {sid for _, sid in terminals}
    if len(site_ids) != data["n_physical_sites"]:
        raise ValueError("terminal site cardinality mismatch vs n_physical_sites")
    return Graph(grid, states, arcs, terminals), data
