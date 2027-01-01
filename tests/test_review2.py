"""Focused checks for review-2 pair classification and forecast counting."""

from dart_ev.flagship.review2 import _classify_pair, _event_class, classify_lookup_bins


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


def test_final_lookup_in_the_next_bin_counts_as_multi_bin():
    result = classify_lookup_bins([3, 3, 3, 4], 1200.0, 1210.0, 300)
    assert result["lookup_multi_bin"] is True
    assert result["final_lookup_starts_new_bin"] is True
    assert result["counted_multi_bin"] is True
    assert result["last_movement_crossing_without_lookup"] is False


def test_crossing_during_the_last_movement_without_a_new_lookup_does_not_count():
    result = classify_lookup_bins([3, 3, 3, 3], 1196.0, 1204.0, 300)
    assert result["lookup_multi_bin"] is False
    assert result["counted_multi_bin"] is False
    assert result["last_movement_crossing_without_lookup"] is True


def test_earlier_lookup_in_a_later_bin_counts():
    result = classify_lookup_bins([3, 4, 4, 4], 1205.0, 1215.0, 300)
    assert result["counted_multi_bin"] is True
    assert result["final_lookup_starts_new_bin"] is False
