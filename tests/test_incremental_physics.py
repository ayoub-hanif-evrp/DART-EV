from dart_ev.incremental.energy import Inverse
from dart_ev.incremental.forecast import energy_samples, traffic_time
from dart_ev.incremental.sumo_trace import Tick, account


VEHICLE = {
    "mass_kg": 1015, "rotating_mass_kg": 32, "propulsion_efficiency": 0.90,
    "recuperation_efficiency": 0.65, "rolling_coefficient": 0.011, "drag_coefficient": 0.31,
    "resistance_area_m2": 1.9, "auxiliary_w": 800,
}


def test_energy_acceleration_braking_and_auxiliary():
    demands = energy_samples([(100, 10, 10), (0, 0, 30)], VEHICLE, entry_speed=0, exit_speed=0)
    assert demands == (16, 7, -9, 7, 0)
    assert Inverse.compile(demands, 45, 20).requirement(20) == 43
    assert Inverse.compile(demands, 42, 20).requirement(20) is None
    assert Inverse.compile((-30, 18), 42, 20).requirement(20) == 20


def test_causal_fallback_current_and_restriction():
    cfg = {"history_bin_s": 300, "minimum_traversals": 3, "current_horizon_s": 300}
    geometry = {"length_m": 100, "speed_mps": 10}
    historical = {"a": {1650: (4, 80)}}
    recent = {"a": [4, 160]}
    event = {"edges": ["a"], "on": 1500, "off": 1700, "speed": 2.0}
    assert traffic_time("a", 1500, 1500, historical, recent, geometry, [], cfg) == (30, "historical+current")
    assert traffic_time("a", 1500, 1500, historical, recent, geometry, event, cfg) == (
        50, "historical+current+restriction"
    )
    assert traffic_time("a", 1800, 1500, historical, recent, geometry, event, cfg) == (10, "free_flow")


def test_migrated_sumo_battery_accounting():
    ticks = [Tick(1, "a_0", 0, 0, 0, -3, 0, 3, 10, 10), Tick(2, ":internal_0", 3, 3, 3, 2, 2, 3, 8, 10)]
    result = account(ticks, 9, 10, 1e-6)
    assert result["clipped_steps"] == 1
    assert result["gross_wh"] == 2 and result["regenerated_wh"] == 3
