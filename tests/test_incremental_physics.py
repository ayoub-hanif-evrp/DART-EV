from xml.etree import ElementTree as ET

import pytest

from dart_ev.incremental.energy import Inverse
from dart_ev.incremental.forecast import energy_samples, traffic_time
from dart_ev.incremental.sumo_replay import adjudicate, state_structure
from dart_ev.incremental.sumo_support import PROBE
from dart_ev.incremental.sumo_trace import Tick, account, first_crossing, read_trace, reconcile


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


def test_last_tick_and_recovery():
    ticks = [Tick(5, "lane_0", 0, 0, 0, 4, 4, 0, 56, 100)]
    trip = ET.fromstring('<tripinfo arrival="6"><battery totalEnergyConsumed="8" totalEnergyRegenerated="0" '
                         'actualBatteryCapacity="52" depleted="0"/></tripinfo>')
    limits = {"xml_absolute_tolerance_wh": .001, "tripinfo_absolute_tolerance_wh": .1, "tripinfo_relative_tolerance": .001}
    assert first_crossing(ticks, 4) is None and first_crossing(ticks, 3) == 5
    assert reconcile(ticks, trip, 60, 100, limits, require_unsaturated=True)["peak_wh"] == 8
    trip.find("battery").set("actualBatteryCapacity", "55")
    with pytest.raises(ValueError, match="terminal counter"):
        reconcile(ticks, trip, 60, 100, limits, require_unsaturated=True)


def test_bad_trace_and_prefix(tmp_path):
    path = tmp_path / "battery.xml"
    path.write_text('<battery-export><timestep time="0"><vehicle id="wrong"/></timestep></battery-export>')
    with pytest.raises(ValueError, match="wrong battery"):
        read_trace(path)
    path.write_text('<battery-export><timestep time="0"/><timestep time="0"/></battery-export>')
    with pytest.raises(ValueError, match="duplicate"):
        read_trace(path)
    a = ET.fromstring('<snapshot><vehicle id="v"><device id="vehroute_v"/></vehicle></snapshot>')
    b = ET.fromstring('<snapshot><vehicle id="v"/></snapshot>')
    assert state_structure(a) == state_structure(b)
    b[0].set("lane", "different")
    assert state_structure(a) != state_structure(b)


def test_censored_and_teleport_are_distinct(tmp_path):
    events = {key: [] for key in ("depart", "arrive", "teleport_start", "teleport_end")}
    pending = {"on_network": False, "pending": True}
    assert adjudicate(tmp_path, {}, {}, {}, .6, None, None, events, pending)["status"] == "censored"
    events["teleport_start"].append((5, PROBE))
    assert adjudicate(tmp_path, {}, {}, {}, .6, 2, None, events, pending)["status"] == "invalid"
