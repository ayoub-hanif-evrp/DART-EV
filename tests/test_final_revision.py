"""Tie-compatible site identities for the final-revision correctness check."""

from dart_ev.flagship.final_revision import _tie_compatible


def test_identical_site_identities_are_accepted():
    assert _tie_compatible([10, 20], ["A", "B"], [10, 20], ["A", "B"])


def test_genuine_threshold_ties_may_reorder_sites():
    assert _tie_compatible([10, 10], ["A", "B"], [10, 10], ["B", "A"])


def test_unique_threshold_site_swaps_are_rejected():
    assert not _tie_compatible([10, 20], ["A", "B"], [10, 20], ["B", "A"])


def test_invalid_identity_substitutions_are_rejected():
    assert not _tie_compatible([10, 20], ["A", "B"], [10, 20], ["A", "C"])
    assert not _tie_compatible([10, 10], ["A", "B"], [10, 10], ["A", "C"])


def test_missing_ranks_require_empty_site_identities():
    assert _tie_compatible([10, None], ["A", None], [10, None], ["A", None])
    assert not _tie_compatible([10, None], ["A", "B"], [10, None], ["A", None])
