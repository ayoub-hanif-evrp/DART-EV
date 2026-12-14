"""Bounded semantic-digest snapshot cache for repeating exact queries.

Caches exact threshold replies under a complete digest of graph + request
inputs. Declared entry budget with LRU eviction. Never precomputes future
revisions; misses recompute via an independent exact backend.
"""

from __future__ import annotations

import hashlib
import struct
from collections import OrderedDict
from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.incremental.forward_search import DemandDrivenBackward


def semantic_graph_digest(graph):
    """Canonical digest of every semantic input affecting exact thresholds.

    Deliberately excludes ``graph.revision`` (monotonic provenance counter).
    Semantically identical snapshots that arise at different revision numbers
    (e.g. A→B→A content cycles) must share a digest so the cache can hit.

    Memoization is keyed by ``graph.revision`` and checked *before* hashing.
    Hashing uses a binary packing path (not JSON) for lifecycle fairness.
    ``OnlineGraph.append_isolates`` bumps revision so new states invalidate memo.
    """
    cached = getattr(graph, "_semantic_digest_memo", None)
    if cached is not None and cached[0] == graph.revision:
        return cached[1]

    h = hashlib.sha256()
    grid = graph.grid
    h.update(struct.pack(
        "<5q",
        int(grid.start_s), int(grid.deadline_s), int(grid.step_s),
        int(grid.capacity_wh), int(grid.reserve_wh),
    ))
    h.update(struct.pack("<I", len(graph.states)))
    for loc, layer in graph.states:
        enc = loc.encode("utf-8")
        h.update(struct.pack("<I", len(enc)))
        h.update(enc)
        h.update(struct.pack("<q", int(layer)))
    arcs = sorted((m.arc for m in graph.arcs.values()), key=lambda a: a.id)
    h.update(struct.pack("<I", len(arcs)))
    for arc in arcs:
        samples = tuple(int(x) for x in arc.samples)
        h.update(struct.pack("<3qI", int(arc.id), int(arc.source), int(arc.target), len(samples)))
        if samples:
            h.update(struct.pack(f"<{len(samples)}q", *samples))
    term_rows = [(state, sorted(sites)) for state, sites in enumerate(graph.terminals) if sites]
    h.update(struct.pack("<I", len(term_rows)))
    for state, sites in term_rows:
        h.update(struct.pack("<II", int(state), len(sites)))
        if sites:
            h.update(struct.pack(f"<{len(sites)}q", *[int(s) for s in sites]))
    digest = h.hexdigest()
    try:
        graph._semantic_digest_memo = (graph.revision, digest)
    except Exception:
        pass
    return digest


def request_digest(graph, source, k, *, witnesses: bool, graph_digest: str | None = None):
    gdig = graph_digest if graph_digest is not None else semantic_graph_digest(graph)
    return hashlib.sha256(
        f"{gdig}|{int(source)}|{int(k)}|{int(witnesses)}".encode()
    ).hexdigest()


@dataclass
class SnapshotCosts:
    digest_ms: float = 0.0
    lookup_ms: float = 0.0
    miss_compute_ms: float = 0.0
    eviction_count: int = 0
    hits: int = 0
    misses: int = 0
    entries: int = 0
    storage_bytes: int = 0


@dataclass
class BoundedSnapshotCache:
    """Exact query snapshot cache with a hard entry budget.

    Default ``max_entries=32`` holds several recurring graph snapshots ×
    multi-origin request keys for the flagship lifecycle panels.
    """

    max_entries: int = 32
    costs: SnapshotCosts = field(default_factory=SnapshotCosts)
    _store: OrderedDict = field(default_factory=OrderedDict)

    def __post_init__(self):
        if int(self.max_entries) < 1:
            raise ValueError("max_entries must be >= 1")
        self.max_entries = int(self.max_entries)

    def clear(self):
        self._store.clear()
        self.costs.entries = 0
        self.costs.storage_bytes = 0

    def _evict_if_needed(self):
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)
            self.costs.eviction_count += 1
        self.costs.entries = len(self._store)

    def query_thresholds(self, graph, source, k, *, witnesses=False, graph_digest=None):
        started = perf_counter_ns()
        key = request_digest(
            graph, source, k, witnesses=witnesses, graph_digest=graph_digest
        )
        self.costs.digest_ms += (perf_counter_ns() - started) / 1e6

        looked = perf_counter_ns()
        hit = self._store.get(key)
        self.costs.lookup_ms += (perf_counter_ns() - looked) / 1e6
        if hit is not None:
            self._store.move_to_end(key)
            self.costs.hits += 1
            return hit["thresholds"], hit.get("witnesses")

        self.costs.misses += 1
        miss = perf_counter_ns()
        backend = DemandDrivenBackward(graph, k)
        labels = backend.labels(source)
        thresholds = [{"site": label.site, "threshold_wh": label.need_wh} for label in labels]
        wit = None
        if witnesses:
            wit = [backend.witness(source, label.site) for label in labels]
        self.costs.miss_compute_ms += (perf_counter_ns() - miss) / 1e6

        record = {"thresholds": thresholds, "witnesses": wit}
        approx = 64 + 32 * len(thresholds) + (0 if wit is None else 128 * len(wit))
        self._store[key] = record
        self.costs.storage_bytes += approx
        self._evict_if_needed()
        return thresholds, wit

    def query_batch(self, graph, sources: dict, k, *, witnesses=False, content_digest=None):
        """Multi-origin query: one digest; shared demand backend for misses.

        If ``content_digest`` is provided (scenario/field fingerprint proved
        equivalent to the expanded graph), it is used instead of hashing the
        full graph — required for fair lifecycle snapshot baselines.
        """
        started = perf_counter_ns()
        gdig = content_digest if content_digest is not None else semantic_graph_digest(graph)
        self.costs.digest_ms += (perf_counter_ns() - started) / 1e6

        out = {}
        miss_by_key = {}  # key -> (source, [origins])
        for origin, source in sources.items():
            key = request_digest(
                graph, source, k, witnesses=witnesses, graph_digest=gdig
            )
            looked = perf_counter_ns()
            hit = self._store.get(key)
            self.costs.lookup_ms += (perf_counter_ns() - looked) / 1e6
            if hit is not None:
                self._store.move_to_end(key)
                self.costs.hits += 1
                out[origin] = [row["threshold_wh"] for row in hit["thresholds"]]
            else:
                bucket = miss_by_key.setdefault(key, (source, []))
                bucket[1].append(origin)

        if miss_by_key:
            miss = perf_counter_ns()
            backend = DemandDrivenBackward(graph, k)
            for key, (source, origins) in miss_by_key.items():
                self.costs.misses += 1
                labels = backend.labels(source)
                thresholds = [
                    {"site": label.site, "threshold_wh": label.need_wh} for label in labels
                ]
                wit = None
                if witnesses:
                    wit = [backend.witness(source, label.site) for label in labels]
                record = {"thresholds": thresholds, "witnesses": wit}
                approx = 64 + 32 * len(thresholds) + (0 if wit is None else 128 * len(wit))
                self._store[key] = record
                self.costs.storage_bytes += approx
                vals = [row["threshold_wh"] for row in thresholds]
                for origin in origins:
                    out[origin] = list(vals)
            self.costs.miss_compute_ms += (perf_counter_ns() - miss) / 1e6
            self._evict_if_needed()
        return out
