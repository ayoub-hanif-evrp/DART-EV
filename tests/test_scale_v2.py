"""Unit checks for scale_v2 schedule generation. No archive required."""

import sys

from dart_ev.flagship.direct_cache import SourceLRU
from dart_ev.flagship.scale_v2 import cache_events, deep_size


def _simulate(events, capacity=32, n_origins=4):
    cache = SourceLRU(capacity)
    origins = [f"o{i}" for i in range(n_origins)]
    cache.store("cold", {o: [0] for o in origins})
    hits = 0
    for event in events:
        key = "cold" if event is None else event["tag"]
        if cache.peek_all(key, origins) is not None:
            hits += 1
        else:
            cache.store(key, {o: [0] for o in origins})
    return hits / len(events)


def test_cache_events_hit_live_window_and_match_targets():
    for rate in (0.0, 0.25, 0.50, 0.75, 1.0):
        events = cache_events(rate, 20)
        assert len(events) == 20
        assert _simulate(events) == rate
        assert cache_events(rate, 20) == events


def test_deep_size_counts_nested_labels():
    payload = {"a": [1, 2, {"b": 3}]}
    assert deep_size(payload) > sys.getsizeof(payload)
