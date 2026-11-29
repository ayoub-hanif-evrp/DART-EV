import xml.etree.ElementTree as ET

import pytest

from dart_ev.stage7.decision import (
    POLICIES,
    access_bounds,
    joined_cases,
    metrics_from_choice,
)
from dart_ev.stage7.energy import Tick, account, first_crossing, read_trace, reconcile
from dart_ev.stage7.models import causal_view, profile_cost, route_times
from dart_ev.stage7.runner import adjudicate, state_structure


def tick(t, gross, regen, cap, signed):
    return Tick(t, "lane_0", 0, 0, 0, signed, gross, regen, cap, 100)


def test_first_increment_recovery_and_exact_equality():
    points = [tick(1, 8, 0, 52, 8), tick(2, 10, 0, 50, 2), tick(3, 10, 4, 54, -4)]
    out = account(points, 60, 100, .001)
    assert out["peak_wh"] == 10
    assert out["net_wh"] == 6
    assert first_crossing(points, 9) == 2
    assert first_crossing(points, 10) is None


def test_bounded_capacity_does_not_erase_clipping():
    rows = [tick(1, 0, 4, 100, -4)]
    out = account(rows, 98, 100, .001)
    assert out["peak_wh"] == 0
    assert out["clipped_steps"] == 1


def test_terminal_tripinfo_contains_unexported_arrival_step():
    sample = tick(5, 4, 0, 56, 4)
    trip = ET.fromstring('<tripinfo arrival="6"><battery totalEnergyConsumed="8" totalEnergyRegenerated="0" '
                         'actualBatteryCapacity="52" depleted="0"/></tripinfo>')
    limits = {"xml_absolute_tolerance_wh": .001, "tripinfo_absolute_tolerance_wh": .1, "tripinfo_relative_tolerance": .001}
    assert reconcile([sample],trip,60,100,limits,require_unsaturated=True)["peak_wh"] == 8
    trip.find("battery").set("actualBatteryCapacity", "55")
    with pytest.raises(ValueError, match="terminal counter"):
        reconcile([sample],trip,60,100,limits,require_unsaturated=True)


def test_corrupted_battery_trace_raises(tmp_path):
    path = tmp_path / "battery.xml"
    path.write_text('<battery-export><timestep time="0"><vehicle id="wrong"/></timestep></battery-export>')
    with pytest.raises(ValueError, match="wrong battery"):
        read_trace(path)
    path.write_text('<battery-export><timestep time="0"/><timestep time="0"/></battery-export>')
    with pytest.raises(ValueError, match="duplicate"):
        read_trace(path)


def test_collector_only_state_differences_are_not_physical():
    a = ET.fromstring('<snapshot><vehicle id="v">\n <device id="vehroute_v"/>\n</vehicle></snapshot>')
    b = ET.fromstring('<snapshot><vehicle id="v"/></snapshot>')
    assert state_structure(a) == state_structure(b)
    b[0].set("lane", "different")
    assert state_structure(a) != state_structure(b)


def test_end_of_horizon_and_missing_distinguished():
    assert access_bounds({"status":"censored"},10,1800) == (1800,1800)
    assert access_bounds({"status":"invalid"},10,1800) == (0,1800)
    assert metrics_from_choice(None,None,10,1800)["status"] == "abstained"
    trip={"status":"valid","physical":{"peak_wh":10,"request_to_arrival_s":111}}
    assert access_bounds(trip,10,1800) == (111,111)
    assert access_bounds(trip,9,1800) == (1800,1800)


def test_pending_censor_and_probe_teleport_have_distinct_statuses(tmp_path):
    events={key:[] for key in ("depart","arrive","teleport_start","teleport_end")}
    pending={"on_network":False,"pending":True}
    assert adjudicate(tmp_path,{}, {},{},.6,None,None,events,pending)["status"]=="censored"
    events["teleport_start"].append((5,"s7-probe"))
    assert adjudicate(tmp_path,{}, {},{},.6,2,None,events,pending)["status"]=="invalid"


def test_holdout_view_rejects_future_columns_and_future_horizon():
    current = {"horizon_s":1440,"cutoff_s":1440,"current":{"a":[30,600,3,60]}}
    assert causal_view(current,1440,{"a"})["a"][0] == 30
    with pytest.raises(ValueError, match="future or label"):
        causal_view(current | {"peak_wh":200},1440,{"a"})
    with pytest.raises(ValueError, match="stopped"):
        causal_view(current | {"horizon_s":1500},1440,{"a"})


def test_entry_fusion_uses_predicted_downstream_time():
    route={"route":"candidate","edges":["a","b"],"external_m":2000,"connector_s":[23.]}
    space={key:{"length_m":1000,"speed_mps":10} for key in route["edges"]}
    hist={key:{"snap":[30,300,5,500],"time":[[1200,100],[1800,100]]} for key in space}
    current={key:[30,300,5,750] for key in space}
    obs = route_times([route],space,current,hist,1500,1440,fixed=.5,entry=(0.,180.))["candidate"]
    assert obs["times"]["H+C-entry"] != obs["times"]["H+C-fixed"]
    assert obs["entry_age_s"] > 60
    assert profile_cost([],1500,105) == (105,False)


def test_wrong_draw_and_duplicate_observations_fail_before_decisions():
    a = {"draw":"held-out-1","arm":"U2","route":"a"}
    with pytest.raises(ValueError,match="duplicate or unmatched"):
        joined_cases([a,a],[a],{}, {},{},[])
    with pytest.raises(ValueError,match="duplicate or unmatched"):
        joined_cases([a],[a|{"draw":"held-out-2"}],{}, {},{},[])
    with pytest.raises(ValueError,match="swapped method"):
        joined_cases([a|{"times":{"E-D":10},"energy_wh":{"F0":10}}],[a],{}, {},{},[])


def test_distinct_site_order_statistic_matches_pair_enumeration():
    definitions = [("a", "primary", 9),("b", "primary", 9),("c", "other", 10),("d", "third", 12)]
    context = {"draw":"draw","arm":"R"}
    geometry = {"routes":[{"route":route,"site":site,"origin":"origin"} for route,site,_ in definitions]}
    predictions = []
    observations = []
    for route,_,elapsed in definitions:
        predictions.append(context | {"route":route,"times":{time:elapsed for time,_,_ in POLICIES.values()},
                                      "energy_wh":{energy:1 for _,energy,_ in POLICIES.values()},"anomaly_share":1})
        observations.append(context | {"route":route,"status":"valid",
                                        "physical":{"request_to_arrival_s":elapsed,"peak_wh":1}})
    model = {"historical_route":{},"residuals":{f"{time}/{energy}":[[0,0]] for time,energy,_ in POLICIES.values()}}
    config = {"vehicle":{"reserve_soc":.05,"capacity_wh":100},
              "experiment":{"loss_horizon_s":100,"risk_primary":.10,"risk_sensitivity":[.05,.20]}}
    cases,_ = joined_cases(predictions,observations,geometry,model,config,[.10])
    brute = min((max(t1,t2), min(r1,r2),max(r1,r2)) for r1,s1,t1 in definitions for r2,s2,t2 in definitions if s1!=s2)
    assert all((c["route"],c["second"],c["two_site_bounds"])==(brute[1],brute[2],[brute[0]]*2) for c in cases)
