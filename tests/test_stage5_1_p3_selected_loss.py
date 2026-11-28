import pytest

from dart_ev.stage5_1.p3_selected_loss import freshness_bounds, loss_interval, verify_complete_interaction


def choice(*keys):
    return [{"site_id": str(index), "execution_id": key} for index, key in enumerate(keys)]


def test_oracle_cancels_and_selected_cov_is_separate():
    r = {"H-A": choice("a", "b"), "C-A": choice("a", "c"), "H-T": choice("b", "c"), "C-T": choice("a", "b"),
         "losses": {"a": (8, 8), "b": (20, 20), "c": (9, 9), "unselected": (0, 60)}}
    u = {**r, "losses": {**r["losses"], "b": (35, 35)}}
    assert loss_interval(r["H-A"], r["losses"], 60) == (20, 20)
    # The independent calculation is unaffected by unselected-candidate loss.
    assert verify_complete_interaction({"R": r, "U": u}, 7.5, 60) == 7.5
    with pytest.raises(ValueError, match="disagree"):
        verify_complete_interaction({"R": r, "U": u}, 8, 60)


def test_common_unknown_is_used_once():
    losses = {"shared": (0, 60), "h": (20, 24), "c": (10, 15)}
    h, c = choice("shared", "h"), choice("shared", "c")
    assert freshness_bounds(h, c, losses, 60) == (0, 14)
    assert freshness_bounds(h, h, losses, 60) == (0, 0)


def test_distinct_sites_required():
    with pytest.raises(ValueError, match="distinct"):
        loss_interval([{"site_id": "a", "execution_id": "p"}, {"site_id": "a", "execution_id": "q"}], {}, 60)
