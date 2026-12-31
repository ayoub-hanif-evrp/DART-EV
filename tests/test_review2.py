"""Focused checks for review-2 pair classification and forecast counting."""

from dart_ev.flagship.review2 import _classify_pair, _event_class


def test_pair_classes_are_exhaustive():
    assert _classify_pair(True, True) == "both"
    assert _classify_pair(True, False) == "only_first"
    assert _classify_pair(False, True) == "only_second"
    assert _classify_pair(False, False) == "neither"


def test_event_classes_separate_broad_local_and_restoration():
    assert _event_class({"kind": "rush"}, None) == "broad"
    assert _event_class({"kind": "single"}, None) == "local"
    assert _event_class(None, {"kind": "rush"}) == "restoration_broad"
    assert _event_class(None, {"kind": "single"}) == "restoration_local"


def test_last_movement_boundary_is_excluded_from_multi_bin_count():
    bins = [3, 3, 3, 4]
    earlier = set(bins[:-1])
    last_only = len(set(bins)) > 1 and len(earlier) == 1
    counted = len(set(bins)) > 1 and not last_only
    assert last_only is True
    assert counted is False
    bins = [3, 4, 4, 4]
    earlier = set(bins[:-1])
    last_only = len(set(bins)) > 1 and len(earlier) == 1
    counted = len(set(bins)) > 1 and not last_only
    assert counted is True
