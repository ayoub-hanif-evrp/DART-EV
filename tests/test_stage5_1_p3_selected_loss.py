import pytest

from dart_ev.stage5_1.outcomes import bounded_regret
from dart_ev.stage5_1.p3_selected_loss import freshness_bounds, loss_interval, verify_complete_interaction


def choice(*keys):
    return [{"site_id": key, "execution_id": key} for key in keys]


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


def test_independent_selected_loss_matches_enumerated_complete_oracle():
    regimes = {"R": {"a": 10, "b": 20, "c": 30, "d": 40}, "U": {"a": 15, "b": 50, "c": 18, "d": 22}}
    predictions = {"H-A": ["a", "b", "c", "d"], "C-A": ["a", "c", "d", "b"],
                   "H-T": ["b", "d", "a", "c"], "C-T": ["c", "d", "b", "a"]}
    regrets = {}
    selected = {}
    for arm, losses in regimes.items():
        results = {}
        for policy, ranking in predictions.items():
            full = [{"site_id": key, "path_hash": key, "prediction_s": i, "restricted_loss_s": losses[key]}
                    for i, key in enumerate(ranking)]
            results[policy] = bounded_regret(full, 2)
        regrets[arm] = sum(results[f"H-{p}"]["regret_s"] - results[f"C-{p}"]["regret_s"] for p in ("A", "T")) / 2
        selected[arm] = {**{policy: choice(*row["selected_sites"]) for policy, row in results.items()},
                         "losses": {key: (value, value) for key, value in losses.items()}}
    assert verify_complete_interaction(selected, regrets["U"] - regrets["R"], 1800) == 35
