"""Energy-unit boundary and migration reconciliation tests (Step 2, R1)."""

import pytest

from dart_ev.incremental.units import (
    energy_schema, require_energy_schema, require_threshold_wh, soc_fraction,
    ticks_to_wh, wh_to_ticks)
from dart_ev.realism.unit_audit import compare_pair, expected_corrected, recompute_statistics


@pytest.mark.parametrize("scale", [1, 10, 100])
def test_ticks_wh_round_trip_at_scales(scale):
    for ticks in (0, 1, 7, 13400, 268000):
        wh = ticks_to_wh(ticks, scale)
        assert wh_to_ticks(wh, scale) == ticks


def test_fractional_wh_and_absent_thresholds():
    assert ticks_to_wh(14984, 10) == 1498.4
    assert ticks_to_wh(46, 10) == 4.6
    assert ticks_to_wh(16080, 10) == 1608
    assert ticks_to_wh(None, 10) is None
    assert wh_to_ticks(None, 10) is None
    assert ticks_to_wh(268000, 10) == 26800


def test_casablanca_capacity_reserve_soc_round_trip():
    """Solver ticks stay internal; physical Wh boundaries convert exactly once."""
    ticks_per_wh = 10
    capacity_wh, reserve_wh, soc06_wh = 26800, 1340, 1608
    assert wh_to_ticks(capacity_wh, ticks_per_wh) == 268000
    assert wh_to_ticks(reserve_wh, ticks_per_wh) == 13400
    assert wh_to_ticks(soc06_wh, ticks_per_wh) == 16080
    assert ticks_to_wh(268000, ticks_per_wh) == capacity_wh
    assert ticks_to_wh(13400, ticks_per_wh) == reserve_wh
    assert ticks_to_wh(16080, ticks_per_wh) == soc06_wh
    assert soc_fraction(soc06_wh, capacity_wh) == pytest.approx(0.06)
    block = energy_schema(ticks_per_wh=ticks_per_wh, capacity_wh=capacity_wh,
                          reserve_wh=reserve_wh, source_file="adapter_export.json")
    assert block["energy_unit"] == "Wh"
    assert require_energy_schema(block, ticks_per_wh=ticks_per_wh)["capacity_wh"] == capacity_wh


def test_unrepresentable_wh_fails_fast():
    with pytest.raises(ValueError):
        wh_to_ticks(1.234, 10)  # would need 12.34 ticks


@pytest.mark.parametrize("charge,capacity", [(-1, 26800), (26801, 26800),
                                             (100, 0), (float("nan"), 26800),
                                             (float("inf"), 26800)])
def test_soc_fraction_rejects_impossible_values(charge, capacity):
    with pytest.raises(ValueError):
        soc_fraction(charge, capacity)


def test_soc_fraction_values():
    assert soc_fraction(1608, 26800) == pytest.approx(0.06)
    assert soc_fraction(0, 26800) == 0.0
    assert soc_fraction(26800, 26800) == 1.0


def test_threshold_bounds_and_schema_metadata():
    assert require_threshold_wh(1340, 26800, 1340) == 1340
    assert require_threshold_wh(None, 26800, 1340) is None
    with pytest.raises(ValueError):
        require_threshold_wh(1000, 26800, 1340)  # below reserve
    with pytest.raises(ValueError):
        require_threshold_wh(30000, 26800, 1340)  # above capacity
    block = energy_schema(ticks_per_wh=10, capacity_wh=26800, reserve_wh=1340,
                          source_file="x.json")
    assert require_energy_schema(block, ticks_per_wh=10) is block
    with pytest.raises(ValueError):
        require_energy_schema(block | {"energy_unit": "ticks"})
    with pytest.raises(ValueError):
        require_energy_schema(block | {"ticks_per_wh": 100}, ticks_per_wh=10)
    with pytest.raises(ValueError):
        require_energy_schema({"schema_version": 99, "energy_unit": "Wh",
                               "ticks_per_wh": 10, "capacity_wh": 26800, "reserve_wh": 1340})


def _mini_rows():
    part3 = [{"origin": "1499531393", "phase": "restriction", "menu": "static",
              "gap_first_wh": 46, "gap_second_wh": None,
              "exact_thresholds": {"0": 14984}, "menu_thresholds": {},
              "coverage": [{"battery_wh": 16080, "exact_sites": 1, "menu_sites": 0}]},
             {"origin": "x", "phase": "initial", "menu": "refreshed",
              "gap_first_wh": 0, "gap_second_wh": 456,
              "exact_thresholds": {"0": 10}, "menu_thresholds": {"0": 10},
              "coverage": [{"battery_wh": 16080, "exact_sites": 1, "menu_sites": 1}]}]
    return {"part3": part3}


def test_audit_statistics_and_migration_tamper_detection():
    rows = _mini_rows()
    stats = recompute_statistics(rows)
    assert (stats["first_gap_cells"], stats["first_gap_positive"], stats["first_gap_zero"]) == (2, 1, 1)
    assert stats["miss_cells"] == 1 and stats["refreshed_miss_cells"] == 0
    assert stats["diagnostic_exact_threshold_ticks"] == 14984

    original = {"gap_first_wh": 46, "thresholds_wh": [14984, None],
                "site_thresholds": {"0": 14984}}
    corrected = expected_corrected(original) | {
        "units": {"schema_version": 1, "energy_unit": "Wh", "ticks_per_wh": 10,
                  "capacity_wh": 26800, "reserve_wh": 1340}}
    assert compare_pair(original, corrected) == []
    # A factor-of-ten mistake (the original R1 defect) must be rejected.
    tampered = json_clone(corrected)
    tampered["gap_first_wh"] = 46
    assert compare_pair(original, tampered) != []
    tampered_schema = json_clone(corrected)
    tampered_schema["units"] = tampered_schema["units"] | {"energy_unit": "ticks"}
    assert compare_pair(original, tampered_schema) != []


def json_clone(value):
    import copy
    return copy.deepcopy(value)
