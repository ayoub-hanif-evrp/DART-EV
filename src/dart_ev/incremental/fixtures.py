"""Self-contained no-network example and deterministic verification fixtures."""

import random

from .graph import Arc, Batch, Graph, Grid
from .schema import MODEL_CONTRACT, digest


def demo_graph():
    return Graph(
        Grid(3600, 3630, 10, 20, 3),
        [("origin", 0), ("junction", 1), ("site A", 2), ("site B", 3)],
        [Arc(0, 0, 1, (4, -2)), Arc(1, 1, 2, (3,)), Arc(2, 1, 3, (6, -3)),
         Arc(3, 2, 3, (-1, 2))],
        [(2, 101), (3, 202)],
    )


def demo_metadata():
    return {
        "model_sha256": digest(MODEL_CONTRACT),
        "station_inventory_sha256": digest([101, 202]),
        "forecast_issue_utc": "2026-01-01T00:00:00Z",
    }


def tiny(seed):
    rng = random.Random(seed)
    width, layers = rng.randint(1, 4), rng.randint(1, 4)
    capacity = rng.randint(1, 8)
    grid = Grid(0, layers - 1, 1, capacity, rng.randrange(capacity + 1))
    states = [(str(x), t) for t in range(layers) for x in range(width)]
    allowed = [(i, j) for i in range(len(states)) for j in range(len(states)) if states[i][1] < states[j][1]]
    arcs = [Arc(a, *rng.choice(allowed), tuple(rng.randint(-capacity, capacity)
                                            for _ in range(rng.randint(1, 4))))
            for a in range(rng.randrange(3 * len(allowed) // 4 + 1))]
    terminals = [(i, s) for i in range(len(states)) for s in range(5) if rng.random() < 0.18]
    return rng, grid, states, arcs, terminals, allowed


def tiny_edit(rng, graph, allowed, next_id):
    existing = list(graph.arcs)
    rng.shuffle(existing)
    delete, upsert = [], []
    for arc_id in existing[:rng.randrange(min(4, len(existing)) + 1)]:
        old = graph.arcs[arc_id].arc
        if rng.random() < 0.4:
            delete.append(arc_id)
        else:
            endpoints = (old.source, old.target) if rng.random() < 0.5 else rng.choice(allowed)
            upsert.append(Arc(arc_id, *endpoints, (rng.randint(-5, 5),)))
    if allowed and rng.random() < 0.65:
        upsert.append(Arc(next_id, *rng.choice(allowed), (rng.randint(-5, 5), rng.randint(-5, 5))))
    terminal = (rng.randrange(len(graph.states)), rng.randrange(6), bool(rng.randrange(2)))
    return Batch(tuple(upsert), tuple(delete), (terminal,))
