from __future__ import annotations

import xml.etree.ElementTree as ET
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
import pytest

from dart_ev.energy.model import EnergyParams
from dart_ev.energy.probes import _run_scenario_with_probes
from dart_ev.stage5.analyze import destination_balanced_mae, destination_cluster_bootstrap
from dart_ev.stage5.teleport_audit import parse_vehroute_teleports
from dart_ev.stage5_1.evidence import (
    PhysicalRoute, exact_trip, execution_identity, file_hash, fingerprint, register_execution,
    verified_events, verified_manifest, write_json,
)
from dart_ev.stage5_1.measurement import (
    aggregate_window, completed_window, physical_traversals, route_energy, soc_thresholds,
)
from dart_ev.stage5_1.outcomes import bounded_regret, join_roles, paired_benefit, probe_outcome


def test_exact_trip_id_and_malformed_inputs(tmp_path):
    path = tmp_path / "trip.xml"
    path.write_text('<tripinfos><tripinfo id="background"/><tripinfo id="p" duration="3"/></tripinfos>')
    assert exact_trip(path, "p")["duration"] == "3"
    with pytest.raises(ValueError, match="missing tripinfo"):
        exact_trip(path, "missing")
    path.write_text('<tripinfos><tripinfo id="p"/><tripinfo id="p"/></tripinfos>')
    with pytest.raises(ValueError, match="duplicate"):
        exact_trip(path, "p")
    path.write_text('<tripinfos><tripinfo id="p">')
    with pytest.raises(ET.ParseError):
        exact_trip(path, "p")


def test_legacy_argv_passes_real_seed(tmp_path):
    with (
        patch("dart_ev.energy.probes.sumo_binary", return_value=tmp_path / "sumo"),
        patch("dart_ev.energy.probes.subprocess.run") as run,
    ):
        _run_scenario_with_probes("test", tmp_path / "p", tmp_path, tmp_path / "d", tmp_path / "n", 0, 10, seed=89)
    assert run.call_args.args[0][-2:] == ["--seed", "89"]


def test_manifest_validates_cache_and_seed(tmp_path):
    payload = tmp_path / "data.xml"
    payload.write_text("record")
    identity = {"behavior_seed": 209, "sumo_version": "1.28.0", "configuration_sha256": "test"}
    doc = {
        "identity": identity, "execution_id": fingerprint(identity), "returncode": 0, "effective_seed": 209,
        "error": None, "argv": ["sumo", "--seed", "209"], "sumo_version": "1.28.0", "started_utc": "start",
        "ended_utc": "end", "configuration_sha256": "test", "outputs": {"data.xml": file_hash(payload)},
    }
    write_json(tmp_path / "manifest.json", doc)
    assert verified_manifest(tmp_path, identity, ("data.xml",)) == doc
    with pytest.raises(ValueError, match="disagrees"):
        verified_manifest(tmp_path, {**identity, "network_sha256": "different"}, ("data.xml",))
    payload.write_text("altered")
    with pytest.raises(ValueError, match="altered output"):
        verified_manifest(tmp_path, identity, ("data.xml",))
    with pytest.raises(ValueError):
        write_json(tmp_path / "manifest.json", {"duration": float("nan")})


def test_full_route_identity_and_forced_collision():
    route = PhysicalRoute(("from", "to"), 0, "end", "profile")
    other = PhysicalRoute(("elsewhere", "to"), 0, "end", "profile")
    assert route.path_hash != other.path_hash
    registry = {}
    with patch("dart_ev.stage5_1.evidence.fingerprint", return_value="same"):
        register_execution(registry, execution_identity({"behavior_seed": 2}, route))
        with pytest.raises(ValueError, match="collision"):
            register_execution(registry, execution_identity({"behavior_seed": 2}, other))
    with pytest.raises(ValueError):
        PhysicalRoute((), 0, "end", "profile")


def test_physical_distance_and_soc_classes():
    same = PhysicalRoute(("a",), 10, 10, "v")
    assert route_energy(same, {"a": 100}, 0, EnergyParams(0.1, 0)) == 0
    path = PhysicalRoute(("a", "b", "c"), 10, 30, "v")
    assert route_energy(path, {"a": 90, "b": 50, "c": 60}, 5, EnergyParams(1, 0)) == pytest.approx(0.16)
    with pytest.raises(ValueError):
        PhysicalRoute(("a",), 10, 9, "v")
    values = {"capacity_kwh": 26.8, "reserve_soc": 0.05, "tolerance": 1e-9}
    assert soc_thresholds(0, 0, departure_soc=0.05, **values)["classification"] == "nonbinding"
    assert soc_thresholds(1, 2, departure_soc=0.12, **values)["classification"] == "binding"
    assert soc_thresholds(1, 2, departure_soc=0.06, **values)["classification"] == "infeasible"
    assert soc_thresholds(None, None, departure_soc=0.3, **values)["classification"] == "unreachable"


def _outcome(overrides=None, *, route_xml=None, event_overrides=None, pending=()):
    route = PhysicalRoute(("a", "b"), 0, "end", "v")
    trip = {
        "id": "p", "vType": "ev_v", "vaporized": "", "depart": "11", "arrival": "20", "duration": "9",
        "departDelay": "1", "rerouteNo": "0", "departLane": "a_0", "arrivalLane": "b_0",
        "departPos": "0", "arrivalPos": "90", "routeLength": "120",
    }
    events = {"departed": {"p": [12]}, "arrived": {"p": [21]}, "teleport_start": {}, "teleport_end": {}}
    vehicle = ET.fromstring(route_xml or '<vehicle id="p"><route edges="a :j b" exitTimes="12 13 20"/></vehicle>')
    return probe_outcome(
        "p", route, {**trip, **(overrides or {})}, vehicle, {**events, **(event_overrides or {})},
        requested_s=10, horizon_s=21, clock_tolerance_s=1, endpoint_tolerance_m=0.001,
        endpoint_lanes={"b_0": 90}, at_horizon=set(pending),
        trace=[{"t": time, "edge": "a" if time < 14 else "b"} for time in range(12, 21)],
    )


@pytest.mark.parametrize(("overrides", "reason"), [
    ({"id": "background"}, "wrong_probe_id"),
    ({"duration": "19"}, "clock_mismatch"),
    ({"duration": "NaN"}, "malformed_raw_record"),
    ({"arrival": "Inf"}, "malformed_raw_record"),
    ({"arrivalPos": "89.99"}, "endpoint_position_mismatch"),
    ({"arrivalLane": "other_0"}, "endpoint_lane_mismatch"),
    ({"rerouteNo": "1"}, "unexpected_reroute"),
    ({"vaporized": "teleport"}, "removed_or_unknown_removal_status"),
])
def test_outcome_invalid_cases(overrides, reason):
    assert _outcome(overrides)["reason"].startswith(reason)


def test_outcome_success_route_mismatch_teleport_and_censoring():
    assert _outcome()["request_to_arrival_s"] == 10
    wrong = '<vehicle id="p"><route edges="a unexpected b" exitTimes="12 13 20"/></vehicle>'
    assert _outcome(route_xml=wrong)["reason"] == "physical_route_mismatch"
    assert _outcome(event_overrides={"teleport_start": None})["reason"] == "unknown_teleport_evidence"
    assert _outcome(event_overrides={"teleport_start": {"p": [15]}})["reason"] == "teleported"
    assert _outcome({"arrival": "-1", "vaporized": "end"}, event_overrides={"arrived": {}}, pending={"p"})["status"] == "censored"
    assert _outcome({"arrival": "-1"}, event_overrides={"arrived": {}})["status"] == "invalid"


def test_contiguous_event_stream_required():
    row = {"t": 1, "departed": [], "arrived": [], "teleport_start": [], "teleport_end": []}
    assert verified_events([row], 0, 1, 1)["teleport_start"] == {}
    with pytest.raises(ValueError, match="missing"):
        verified_events([row], 0, 2, 1)
    with pytest.raises(ValueError, match="invalid teleport"):
        verified_events([{**row, "teleport_start": None}], 0, 1, 1)


def test_background_partial_and_teleported_filter(tmp_path):
    path = tmp_path / "v.xml"
    path.write_text(
        '<routes><vehicle id="a" depart="0"><route edges="e1 :j e2 e3" exitTimes="3 4 7 -1"/></vehicle>'
        '<vehicle id="b" depart="0"><route edges="e1 :j e2 e3" exitTimes="3 4 7 10"/></vehicle>'
        '<vehicle id="bad" depart="0"><route edges="e1 e2 e3" exitTimes="3 NaN 10"/></vehicle></routes>'
    )
    events = {"departed": {"a": [1], "b": [1], "bad": [1]}, "teleport_start": {"b": [6]}, "teleport_end": {}}
    observations, counts = physical_traversals(path, events, observation_end_s=10, step_s=1, exclude=set())
    assert observations == [{"vehicle_id": "a", "edge_id": "e2", "entry_s": 4, "exit_s": 7, "duration_s": 3}]
    assert counts["teleport_affected_traversals"] == counts["malformed_clock"] == 1
    assert parse_vehroute_teleports(path).teleport_count is None


def test_cutoff_and_speed_weighting():
    observations = [
        {"vehicle_id": "p", "edge_id": "a", "entry_s": 3, "exit_s": 20, "duration_s": 17},
        {"vehicle_id": "f", "edge_id": "a", "entry_s": 10, "exit_s": 21, "duration_s": 11},
    ]
    assert completed_window(observations, 20, 10) == observations[:1]
    bins = [
        {"begin": 0, "end": 10, "sampledSeconds": 10, "speed": 2},
        {"begin": 10, "end": 20, "sampledSeconds": 30, "speed": 6},
        {"begin": 20, "end": 30, "sampledSeconds": 100, "speed": 100},
    ]
    assert aggregate_window(bins, 20, 20, 100) == {"sampled_seconds": 40, "travel_time_s": 20}


def test_bootstrap_duplicate_destinations():
    df = pd.DataFrame({"dest_edge": ["A", "B", "C"], "abs_error_s": [10, 100, 300]})
    with patch("dart_ev.stage5.analyze.np.random.default_rng",
               return_value=SimpleNamespace(choice=lambda *args, **kwargs: ["A", "A", "C"])):
        result = destination_cluster_bootstrap(df, destination_balanced_mae, seed=1, n_resamples=1)
    assert result["p2_5"] == pytest.approx(106.6667, abs=0.0001)


def test_k_two_join_and_bounded_oracle():
    routes = [
        {"site_id": "a", "path_hash": "a1", "prediction_s": 1, "restricted_loss_s": 19},
        {"site_id": "a", "path_hash": "a2", "prediction_s": 2, "restricted_loss_s": 5},
        {"site_id": "b", "path_hash": "b1", "prediction_s": 3, "restricted_loss_s": 9},
    ]
    assert bounded_regret(routes, 2)["regret_s"] == 10
    assert bounded_regret(routes[:2], 2) is None
    assert paired_benefit(12, 10) == 2
    roles = [
        {"case_id": "c", "policy": p, "k": 2, "role": role, "site_id": site, "execution_id": route, "path_hash": route}
        for p in ("A", "B") for role, site, route in (("primary", "a", "a1"), ("secondary", "b", "b1"))
    ]
    outcomes = [{"execution_id": route, "path_hash": route} for route in ("a1", "b1")]
    assert len(join_roles(roles, outcomes)) == 4
    with pytest.raises(ValueError, match="duplicate execution"):
        join_roles(roles, outcomes + outcomes)
    with pytest.raises(ValueError, match="repeated-site"):
        join_roles([roles[0], {**roles[1], "site_id": "a"}], outcomes)
