"""Origin sampling and workload-cluster design for the fair benchmark.

Review step 6.  Origins are sampled from the legal passenger footprint
(finite optimistic free-flow bound to a compatible station) under a
documented geometric rule, never handpicked after seeing timings.  The
eight sealed release origins remain available as a named subset; larger
counts (16/32/64) rebuild the request graph for that count.
"""

import hashlib
import math
import random


def legal_origin_edges(footprint, *, max_optimistic_s=None):
    """Passenger edges with a finite optimistic bound to a station."""
    edges = []
    for edge, bound in footprint.optimistic.items():
        if not math.isfinite(bound):
            continue
        if max_optimistic_s is not None and bound > max_optimistic_s:
            continue
        edges.append(edge)
    return sorted(edges, key=lambda e: (footprint.optimistic[e], e))


def sample_origins(footprint, count, seed, *, max_optimistic_s=None, strata="optimistic_quartiles"):
    """Deterministic origin sample of size ``count`` from the legal footprint.

    Rule ``optimistic_quartiles``: partition legal edges by optimistic-time
    quartiles and round-robin one edge from each quartile (sorted within
    quartile by optimistic time then edge ID).  This spreads near-station
    and far-corridor starts without looking at traffic outcomes.
    """
    legal = legal_origin_edges(footprint, max_optimistic_s=max_optimistic_s)
    if count > len(legal):
        raise ValueError(f"requested {count} origins but only {len(legal)} legal edges")
    if strata != "optimistic_quartiles":
        raise ValueError(f"unknown strata rule {strata}")
    rng = random.Random(seed)
    n = len(legal)
    bins = [legal[i * n // 4: (i + 1) * n // 4] for i in range(4)]
    bins = [b for b in bins if b]
    for bucket in bins:
        rng.shuffle(bucket)
    chosen = []
    while len(chosen) < count:
        for bucket in bins:
            if len(chosen) >= count or not bucket:
                continue
            chosen.append(bucket.pop())
    return sorted(chosen, key=lambda e: (footprint.optimistic[e], e))


def origin_request_sets(footprint, counts, seed, **kwargs):
    """Independent samples for each requested origin count (not nested prefixes)."""
    return {int(c): sample_origins(footprint, int(c), seed + 1000 * int(c), **kwargs)
            for c in counts}


def digest_origins(origins):
    payload = ",".join(origins).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def synthetic_legal_topology(n_edges=80):
    """Portable topology with many legal passenger origins (no private archives).

    Each feeder edge reaches a shared hub station under free-flow optimistic
    bounds, so ``legal_origin_edges`` returns at least ``n_edges`` candidates.
    """
    if n_edges < 4:
        raise ValueError("n_edges must be at least 4")
    roads = {"hub": [10.0, 10.0, [[0.0, 0.0], [10.0, 0.0]], 1]}
    turns = {"hub": {}}
    for i in range(n_edges):
        edge = f"e{i:03d}"
        roads[edge] = [10.0, 10.0, [[float(i), 1.0], [float(i) + 1.0, 1.0]], 1]
        turns[edge] = {"hub": [0, 0.0, []]}
    return {
        "roads": roads,
        "turns": turns,
        "stations": [{"edge": "hub", "arrival_pos_m": 5.0}],
        "origins": [f"e{i:03d}" for i in range(min(8, n_edges))],
    }


def place_hypothetical_sites(topology, total, seed, *, min_length_m=80.0):
    """Deterministic geometry-only placement of hypothetical approach sites.

    Keeps existing real stations and adds extras to reach ``total``.  Never
    labeled as field-validated chargers.  Placement is independent of timings:
    spatial 5×5 cells over topology bounds, seeded within-cell shuffle, and a
    seed-dependent cell traversal rotation for a second representative layout.
    """
    from copy import deepcopy

    real = list(topology["stations"])
    extra = total - len(real)
    if extra < 0:
        raise ValueError(f"total {total} < existing stations {len(real)}")
    if extra == 0:
        return deepcopy(topology), {
            "placement_seed": seed, "added_edges": [], "site_ids": [s.get("site", i) for i, s in enumerate(real)],
            "total": total, "hypothetical": False,
        }
    if "bounds" not in topology:
        raise ValueError("topology bounds required for spatial placement")
    x0, y0, x1, y1 = topology["bounds"]
    taken = {s["edge"] for s in real} | set(topology.get("origins") or ())
    candidates = []
    for edge, row in topology["roads"].items():
        length, points = row[0], row[2]
        if length < min_length_m or edge in taken:
            continue
        mx, my = points[len(points) // 2]
        cell = (min(4, int((mx - x0) / max(1e-9, x1 - x0) * 5)),
                min(4, int((my - y0) / max(1e-9, y1 - y0) * 5)))
        candidates.append((edge, length, cell))
    by_cell = {}
    for candidate in candidates:
        by_cell.setdefault(candidate[2], []).append(candidate)
    rng = random.Random(seed)
    for cell in by_cell:
        by_cell[cell].sort(key=lambda c: (-c[1], c[0]))
        # Seeded perturbation of near-ties without looking at timings.
        bucket = by_cell[cell]
        rng.shuffle(bucket)
        bucket.sort(key=lambda c: (-int(c[1] // 50), c[0]))
    cells = sorted(by_cell)
    rotate = seed % max(1, len(cells))
    cells = cells[rotate:] + cells[:rotate]
    chosen, used = [], set()
    while len(chosen) < extra:
        progressed = False
        for cell in cells:
            for candidate in by_cell[cell]:
                if candidate[0] not in used:
                    used.add(candidate[0])
                    chosen.append(candidate)
                    progressed = True
                    break
            if len(chosen) >= extra:
                break
        if not progressed:
            break
    if len(chosen) < extra:
        raise ValueError(f"only {len(chosen)} placeable edges for requested extra {extra}")
    new_topology = deepcopy(topology)
    added = []
    for i, (edge, length, _) in enumerate(chosen):
        site_id = f"hypothetical/H{i + 1:03d}"
        added.append({
            "site": site_id, "edge": edge, "arrival_pos_m": length / 2,
            "name": "Hypothetical candidate site", "hypothetical": True,
        })
    new_topology["stations"] = real + added
    return new_topology, {
        "placement_seed": seed,
        "added_edges": [row["edge"] for row in added],
        "site_ids": [s.get("site", i) for i, s in enumerate(new_topology["stations"])],
        "total": total,
        "hypothetical": True,
        "rule": "spatial_cells_seeded",
    }
