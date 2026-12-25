"""Unit checks for the final evaluation schedule. No archive required."""

from dart_ev.flagship.final_eval import CACHE_METHODS, INVENTORIES, SEEDS, _limits_for
from dart_ev.flagship.scale_v2 import cache_events


def test_cache_events_cover_requested_lengths():
    for n in (20, 50, 100, 200):
        events = cache_events(0.5, n)
        assert len(events) == n
        assert cache_events(0.5, n) == events


def test_horizon_limits_are_predeclared():
    assert _limits_for({"horizon": 300})["max_index_arcs"] == 1500000
    assert _limits_for({"horizon": 900})["max_index_states"] == 1200000
    assert _limits_for({"horizon": 1800})["max_index_arcs"] == 8000000


def test_design_constants():
    assert INVENTORIES == (3, 10, 25, 50, 100)
    assert len(SEEDS) == 3
    assert CACHE_METHODS == ("index-topk", "cached-topk", "cached-demand")
