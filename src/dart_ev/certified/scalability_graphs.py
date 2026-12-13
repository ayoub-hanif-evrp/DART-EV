"""Progressive structured DAG generators for confirmatory scalability panels (14R-H1).

Design targets (not promised completions): 100–500, 1k–5k, 10k–50k, optional 100k+.
"""

from __future__ import annotations

import math
import random

from dart_ev.incremental import Arc, Graph, Grid


SCALE_BANDS = (
    {"id": "S100", "target_states": 100, "layers": 10, "width": 10},
    {"id": "S500", "target_states": 500, "layers": 20, "width": 25},
    {"id": "S1k", "target_states": 1000, "layers": 25, "width": 40},
    {"id": "S5k", "target_states": 5000, "layers": 50, "width": 100},
    {"id": "S10k", "target_states": 10000, "layers": 50, "width": 200},
    {"id": "S50k", "target_states": 50000, "layers": 100, "width": 500},
    {"id": "S100k", "target_states": 100000, "layers": 100, "width": 1000},
)


def make_structured_dag(
    seed: int,
    *,
    layers: int,
    width: int,
    out_degree: int = 2,
    site_density: float = 0.15,
    capacity: int = 64,
    reserve: int = 2,
    band_id: str | None = None,
):
    """Layered DAG with controlled branching and site density.

    States = layers * width. Arcs only forward in time.
    """
    rng = random.Random(int(seed))
    layers = int(layers)
    width = int(width)
    out_degree = max(1, int(out_degree))
    states = [(f"n{loc}", t) for t in range(layers) for loc in range(width)]
    index_of = {s: i for i, s in enumerate(states)}
    arcs = []
    aid = 0
    for t in range(layers - 1):
        for loc in range(width):
            src = index_of[(f"n{loc}", t)]
            for _ in range(out_degree):
                # Prefer local targets; occasional long jumps for realism.
                if rng.random() < 0.15 and t + 2 < layers:
                    dt = rng.randint(2, min(4, layers - 1 - t))
                else:
                    dt = 1
                tgt_loc = (loc + rng.randint(-2, 2)) % width
                tgt = index_of[(f"n{tgt_loc}", t + dt)]
                samples = tuple(rng.randint(-4, 10) for _ in range(rng.randint(1, 3)))
                arcs.append(Arc(aid, src, tgt, samples))
                aid += 1
    terminals = []
    for s in states:
        if rng.random() < float(site_density):
            terminals.append((index_of[s], rng.randint(0, max(1, int(site_density * 20)))))
    grid = Grid(0, layers - 1, 1, int(capacity), int(reserve))
    graph = Graph(grid, states, arcs, terminals)
    meta = {
        "generator": "structured_layered_dag",
        "seed": int(seed),
        "band_id": band_id,
        "n_states": len(states),
        "n_arcs": len(arcs),
        "n_terminal_pairs": len(terminals),
        "n_physical_sites": len({site for _, site in terminals}),
        "layers": layers,
        "width": width,
        "out_degree": out_degree,
        "site_density": site_density,
        "design_target": True,
        "note": "Design-scale synthetic; completion not promised under resource caps.",
    }
    return graph, meta


def make_band_graph(seed: int, band_id: str, **overrides):
    band = next(b for b in SCALE_BANDS if b["id"] == band_id)
    layers = int(overrides.get("layers", band["layers"]))
    width = int(overrides.get("width", band["width"]))
    # Adjust width so layers*width ~= target when overrides absent.
    target = int(band["target_states"])
    if "layers" not in overrides and "width" not in overrides:
        width = max(2, int(math.ceil(target / layers)))
    return make_structured_dag(
        seed,
        layers=layers,
        width=width,
        out_degree=int(overrides.get("out_degree", 2)),
        site_density=float(overrides.get("site_density", 0.12)),
        capacity=int(overrides.get("capacity", 64)),
        reserve=int(overrides.get("reserve", 2)),
        band_id=band_id,
    )


def band_catalog():
    return [dict(b) for b in SCALE_BANDS]
