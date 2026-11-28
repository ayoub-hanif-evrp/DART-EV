from xml.etree import ElementTree as ET

import pytest

from dart_ev.stage5_1.p3_manipulation import aggregate, lane_occupancies, physical_passages, raw_measures


@pytest.mark.parametrize("cutoff", (1440, 2040))
def test_only_five_complete_aggregate_bins_enter_cutoff(tmp_path, cutoff):
    path = tmp_path / "edge.xml"
    items = [(begin, begin + 60, 10) for begin in range(cutoff - 300, cutoff, 60)]
    items += [(cutoff - 1, cutoff + 59, 1000), (cutoff, cutoff + 60, 2000)]
    path.write_text("<meandata>" + "".join(
        f'<interval begin="{begin}" end="{end}"><edge id="a" sampledSeconds="60" speed="{speed}" '
        'waitingTime="0" entered="1" left="1" arrived="0"/></interval>'
        for begin, end, speed in items
    ) + "</meandata>", encoding="utf-8")
    table, boundaries = raw_measures(path, cutoff, 300, "edge")
    assert boundaries == list(range(cutoff - 300, cutoff, 60))
    assert aggregate(["a"], table)["weighted_speed_mps"] == 10
    assert aggregate(["a"], table)["sampled_vehicle_s"] == 300


@pytest.mark.parametrize("cutoff", (1440, 2040))
def test_full_corridor_exit_boundary_and_teleport_exclusion(cutoff):
    road = "origin a :j b destination"
    def vehicle(name, exit_time):
        return ET.fromstring(
            f'<vehicle id="{name}" depart="0"><route edges="{road}" exitTimes="'
            f'{cutoff - 80} {cutoff - 50} {cutoff - 30} {exit_time} -1"/></vehicle>'
        )
    records = {key: vehicle(key, value) for key, value in
               (("closed", cutoff), ("future", cutoff + 1), ("teleported", cutoff))}
    plan = {name: ["origin", "a", "b", "destination"] for name in records}
    events = {"departed": {key: [1] for key in records}, "teleport_start": {"teleported": [cutoff - 20]}, "teleport_end": {}}
    passages, counts = physical_passages(records, plan, events, ["a", "b"], cutoff, 300)
    assert passages == {"closed": 80}
    assert counts["invalid_clock"] == 1
    assert counts["teleport_affected_window_passage"] == 1


def test_count_only_lane_record_has_zero_occupancy():
    assert lane_occupancies({"x_0": [(1140, {"sampledSeconds": "0", "laneChangedTo": "1"})]}, 300) == {
        "x_0": {"mean_occupancy_percent": 0, "max_bin_occupancy_percent": 0}
    }
