"""Unit checks for the scale_v1 schedule generator. No archive required."""

from dart_ev.flagship.scale_v1 import CORE_METHODS, SIX_METHODS, _cache_events, _pad


def test_pad_uses_none_for_missing_ranks():
    assert _pad([4], 3) == [4, None, None]
    assert _pad([1, 2, 3, 4], 2) == [1, 2]


def test_cache_event_targets_are_deterministic():
    zero = _cache_events(0.0, 20, 1)
    full = _cache_events(1.0, 20, 1)
    mid = _cache_events(0.5, 20, 1)
    assert len(zero) == len(full) == len(mid) == 20
    assert all(event is not None for event in zero)
    assert all(event is None for event in full)
    assert any(event is None for event in mid)
    assert any(event is not None for event in mid)
    tags = [event["tag"] for event in zero]
    assert len(set(tags)) == 20
    assert _cache_events(0.5, 20, 99) == mid


def test_method_sets_keep_original_six_and_allsite_baseline():
    assert "cached-topk" in SIX_METHODS
    assert "allsite-rebuild" in CORE_METHODS
    assert "topk-repair" in CORE_METHODS
