"""Exact threshold cache with direct reconciliation on a miss.

A complete cache hit returns stored thresholds and leaves the solver at its last
materialized field. A miss updates once from that field to the requested absolute
field, queries, and stores the answers. The supported contract is threshold
vectors only. Witnesses require materialization first.
"""

from __future__ import annotations

from collections import OrderedDict


class SourceLRU:
    """Bounded LRU keyed by (complete scenario digest, origin). Capacity is source entries."""

    def __init__(self, max_entries: int = 32):
        if int(max_entries) < 1:
            raise ValueError("max_entries must be >= 1")
        self.max_entries = int(max_entries)
        self._store = OrderedDict()
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def peek_all(self, scenario_key: str, origins):
        keys = [(scenario_key, str(origin)) for origin in origins]
        if any(key not in self._store for key in keys):
            return None
        out = {}
        for origin, key in zip(origins, keys):
            self._store.move_to_end(key)
            out[origin] = list(self._store[key])
        self.hits += len(out)
        return out

    def contains_all(self, scenario_key: str, origins) -> bool:
        return all((scenario_key, str(origin)) in self._store for origin in origins)

    def store(self, scenario_key: str, answers: dict) -> None:
        for origin, values in answers.items():
            key = (scenario_key, str(origin))
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = list(values)
            self.misses += 1
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)
                self.evictions += 1

    @property
    def entries(self) -> int:
        return len(self._store)


def simulate_source_lru(keys, origins, capacity):
    """Offline hit/miss replay. Not a timed measurement."""
    cache = SourceLRU(capacity)
    batch_hits = batch_misses = 0
    for key in keys:
        if cache.peek_all(key, origins) is None:
            batch_misses += 1
            cache.store(key, {origin: [0] for origin in origins})
        else:
            batch_hits += 1
    return {
        "capacity": capacity,
        "batch_hits": batch_hits,
        "batch_misses": batch_misses,
        "source_hits": cache.hits,
        "source_misses": cache.misses,
        "evictions": cache.evictions,
        "entries": cache.entries,
        "simulated": True,
    }
