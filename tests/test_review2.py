"""Focused checks for review-2 pair classification, forecast counting and figure medians."""

import csv
from pathlib import Path

from dart_ev.flagship.review2 import _classify_pair, _event_class, classify_lookup_bins
from dart_ev.flagship.review2_report import figv2_summary_points, summary_median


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


def test_even_block_count_uses_the_average_median():
    values = [1.3417735880694128, 1.553012345, 1.6404726088723833, 1.7908158430931547]
    ordered = sorted(values)
    assert summary_median(values) == (ordered[1] + ordered[2]) / 2
    assert summary_median(values) != ordered[len(ordered) // 2]


def test_figv2_summary_points_match_the_timing_source_csv():
    root = Path(__file__).resolve().parents[1]
    source = list(csv.DictReader(
        (root / "results" / "flagship" / "review2" / "figures" / "FigV2_timing_ratios_source.csv").open(
            encoding="utf-8", newline=""
        )
    ))
    expected = {
        (int(row["step_s"]), int(row["n_queried"]), row["rival"]): float(row["median_ratio"])
        for row in source
    }
    points = figv2_summary_points()
    assert len(points) == 18
    for point in points:
        key = (point["step_s"], point["n_queried"], point["rival"])
        assert abs(point["median_ratio"] - expected[key]) < 1e-12
        assert point["n_blocks"] == 4
    selective_5s_q8 = next(
        point for point in points
        if point["step_s"] == 5 and point["n_queried"] == 8 and point["rival"] == "selective-demand"
    )
    assert round(selective_5s_q8["median_ratio"], 3) == 1.640
