"""Bounded semantic-digest snapshot cache for repeating exact queries (STEP 04B).

Caches exact threshold replies under a complete digest of graph + request
inputs. Declared entry budget with LRU eviction. Never precomputes future
revisions; misses recompute via an independent exact backend.
"""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.incremental.forward_search import DemandDrivenBackward


def semantic_graph_digest(graph):
    """Canonical digest of every semantic input affecting exact thresholds.

    Deliberately excludes ``graph.revision`` (monotonic provenance counter).
    Semantically identical snapshots that arise at different revision numbers
    (e.g. A→B→A content cycles) must share a digest so the cache can hit.
    """
    grid = graph.grid
    payload = {
        "grid": [
            grid.start_s, grid.deadline_s, grid.step_s,
            grid.capacity_wh, grid.reserve_wh,
        ],
        "states": list(graph.states),
        "arcs": [
            [arc.id, arc.source, arc.target, list(arc.samples)]
            for arc in sorted((m.arc for m in graph.arcs.values()), key=lambda a: a.id)
        ],
        "terminals": [
            [state, sorted(sites)]
            for state, sites in enumerate(graph.terminals)
            if sites
        ],
    }
    # Memoize per graph.revision: content is immutable between applies.
    cached = getattr(graph, "_semantic_digest_memo", None)
    if cached is not None and cached[0] == graph.revision:
        return cached[1]
    blob = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    try:
        graph._semantic_digest_memo = (graph.revision, digest)
    except Exception:
        pass
    return digest


def request_digest(graph, source, k, *, witnesses: bool):
    return hashlib.sha256(
        f"{semantic_graph_digest(graph)}|{int(source)}|{int(k)}|{int(witnesses)}".encode()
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
    """Exact query snapshot cache with a hard entry budget."""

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

    def query_thresholds(self, graph, source, k, *, witnesses=False):
        started = perf_counter_ns()
        key = request_digest(graph, source, k, witnesses=witnesses)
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
