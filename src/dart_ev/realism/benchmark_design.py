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
