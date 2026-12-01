"""From-zero SUMO execution with a single optional TraCI-injected EV."""

from __future__ import annotations

import gzip
import hashlib
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4

from dart_ev.incremental.sumo_support import PROBE, digest, load_sumo, read, require, save, sha
from dart_ev.incremental.sumo_trace import exact_trip, number, read_trace, reconcile, xml

TYPE = "dart-ev-probe-type"
LAUNCH = Lock()


def type_xml(vehicle, soc):
    attrs = {"id": TYPE, "vClass": "passenger", "length": "3.74", "mass": str(vehicle["mass_kg"]),
             "emissionClass": "Energy/unknown", "sigma": "0", "speedFactor": "1.0",
             "accel": "2.0", "decel": "4.5", "maxSpeed": "33.33"}
    params = {"has.battery.device": "true", "has.stationfinder.device": "false", "device.battery.capacity": vehicle["capacity_wh"],
              "device.battery.chargeLevel": soc * vehicle["capacity_wh"],
              "maximumPower": vehicle["maximum_power_w"], "frontSurfaceArea": vehicle["resistance_area_m2"],
              "airDragCoefficient": vehicle["drag_coefficient"], "rotatingMass": vehicle["rotating_mass_kg"],
              "radialDragCoefficient": vehicle["radial_drag"], "rollDragCoefficient": vehicle["rolling_coefficient"],
              "propulsionEfficiency": vehicle["propulsion_efficiency"],
              "recuperationEfficiency": vehicle["recuperation_efficiency"],
              "constantPowerIntake": vehicle["auxiliary_w"], "stoppingThreshold": vehicle["stopping_threshold_mps"]}
    model = ET.Element("vType", attrs)
    for key, value in params.items():
        ET.SubElement(model, "param", {"key": key, "value": str(value)})
    return model


def state_structure(element):
    children = [state_structure(child) for child in element if child.tag != "vType" and not
                (child.tag == "device" and child.get("id", "").startswith(("tripinfo_", "vehroute_")))]
    return [element.tag, dict(element.attrib), (element.text or "").strip(), children]


def snapshot(api, path, lane_state):
    api.simulation.saveState(str(path))
    return digest({"time": api.simulation.getTime(), "state": state_structure(xml(path)), "lanes": lane_state})


def execute(directory, config, spec):
    """Retain previous failed attempts and validate completed manifests on resume."""
    executable = load_sumo()
    import traci
    from sumolib.miscutils import getFreeSocketPort
    from traci import constants as tc

    directory = Path(directory).resolve()
    binding = dict(spec) | {"binary": sha(executable), "vehicle": config["vehicle"], "physics": config["physics"],
                            "runner": sha(Path(__file__)), "parser": sha(Path(__file__).with_name("sumo_trace.py"))}
    identity = digest(binding)
    manifest_path = directory / "manifest.json"
    if manifest_path.is_file():
        manifest = read(manifest_path)
        require(manifest["identity"] == identity, f"changed execution identity: {directory}")
        require(all(sha(directory / name) == value for name, value in manifest["files"].items()),
                f"changed outputs: {directory}")
        return manifest
    directory.mkdir(parents=True, exist_ok=True)
    existing = sorted(directory.glob("attempt-*"))
    require(len(existing) < 3, f"technical retry limit reached: {directory}")
    attempt = directory / f"attempt-{len(existing)+1}-{uuid4().hex[:8]}"
    attempt.mkdir()
    started = datetime.now(UTC).isoformat()
    ev = config["vehicle"]
    soc = spec.get("soc", ev["reference_soc"])
    additional = ET.Element("additional")
    additional.append(type_xml(ev, soc))
    monitored = spec.get("measure_edges", [])
    if monitored:
        ET.SubElement(additional, "edgeData", {"id": "dart-ev-observations", "file": "edge.xml.gz", "period": "60",
                      "edges": " ".join(monitored), "excludeEmpty": "true", "withInternal": "false",
                      "end": str(spec["end"])})
    ET.ElementTree(additional).write(attempt / "additional.xml", encoding="utf-8")
    argv = [str(executable), "--net-file", str(Path(spec["network"]).resolve()),
            "--route-files", str(Path(spec["demand"]).resolve()), "--additional-files", "additional.xml",
            "--seed", str(spec["seed"]), "--end", str(spec["end"]), "--step-length", "1",
            "--threads", "1", "--no-step-log", "true", "--duration-log.disable", "true",
            "--time-to-teleport", str(spec.get("teleport_s", 300)), "--precision", "6"]
    if spec.get("edges"):
        argv += ["--battery-output", "battery.xml.gz", "--battery-output.precision", "6",
                 "--tripinfo-output", "tripinfo.xml.gz", "--tripinfo-output.write-unfinished", "true",
                 "--device.tripinfo.probability", "0", "--device.tripinfo.explicit", PROBE]
    if monitored or spec.get("edges"):
        argv += ["--vehroute-output", "vehroute.xml.gz", "--vehroute-output.exit-times", "true",
                 "--vehroute-output.write-unfinished", "true", "--vehroute-output.internal", "true"]
    event_fields = {"depart": tc.VAR_DEPARTED_VEHICLES_IDS, "arrive": tc.VAR_ARRIVED_VEHICLES_IDS,
                    "teleport_start": tc.VAR_TELEPORT_STARTING_VEHICLES_IDS,
                    "teleport_end": tc.VAR_TELEPORT_ENDING_VEHICLES_IDS}
    deadline = time.monotonic() + config["experiment"]["max_run_seconds"]
    api = None
    process = None
    events = {name: [] for name in event_fields}
    probe_seen = None
    departure = arrival = None
    state_hashes, prefix_hashes, lane_trace = {}, {}, {}
    lane_state, event_settings = {}, {}
    current = 0
    at_horizon = None
    event_digest = hashlib.sha256()
    try:
        with (attempt / "stdout.log").open("wb") as stdout, (attempt / "stderr.log").open("wb") as stderr:
            with LAUNCH:
                port = getFreeSocketPort()
                command = argv + ["--remote-port", str(port)]
                process = subprocess.Popen(command, cwd=attempt, stdout=stdout, stderr=stderr)
            save(attempt / "invocation.json", {"argv": command, "identity": identity, "inputs": binding,
                                              "started_utc": started})
            api = traci.connect(port=port, numRetries=60, waitBetweenRetries=.2, proc=process)
            version = api.getVersion()
            require(version[1].endswith(config["binary_version"]), f"unexpected SUMO server: {version}")
            api.simulation.subscribe(tuple(event_fields.values()))
            for event in spec.get("event", []):
                for lane in event["lanes"]:
                    speed, allowed = api.lane.getMaxSpeed(lane), list(api.lane.getAllowed(lane))
                    event_settings[lane] = (event, speed, allowed)
                    lane_state[lane] = [speed, allowed]
            for clock in range(spec["end"] + 1):
                current = clock
                if clock % 60 == 0:
                    require(time.monotonic() <= deadline, "SUMO run exceeded resource clock")
                for lane, (event, original_speed, allowed) in event_settings.items():
                    if clock in (event["on"], event["off"]):
                        speed = original_speed if clock == event["off"] else event["speed"]
                        api.lane.setMaxSpeed(lane, speed)
                        actual = [api.lane.getMaxSpeed(lane), list(api.lane.getAllowed(lane))]
                        require(abs(actual[0] - speed) < 1e-6 and actual[1] == allowed, "lane setting or permission differs")
                        lane_state[lane] = actual
                        lane_trace.setdefault(str(clock), {})[lane] = actual
                if clock in spec.get("state_at", []):
                    state_hashes[str(clock)] = snapshot(api, attempt / f"state-{clock}.xml.gz", lane_state)
                    prefix_hashes[str(clock)] = event_digest.hexdigest()
                if spec.get("edges") and clock == spec["request"]:
                    api.route.add("dart-ev-access-path", spec["edges"])
                    api.vehicle.add(PROBE, "dart-ev-access-path", typeID=TYPE, depart="now", departLane="best",
                                    departPos=str(spec.get("depart_pos", 0)), arrivalPos=spec.get("arrival_pos", "max"))
                    if spec.get("stop"):
                        edge, pos, seconds = spec["stop"]
                        api.vehicle.setStop(PROBE, edge, pos=pos, duration=seconds)
                if clock == spec["end"] or arrival is not None:
                    if spec.get("edges") and arrival is None:
                        at_horizon = {"on_network": PROBE in api.vehicle.getIDList(),
                                      "pending": PROBE in api.simulation.getPendingVehicles()}
                    break
                api.simulationStep()
                frame = {}
                subscribed = api.simulation.getSubscriptionResults()
                require(subscribed is not None, "missing simulation event subscription")
                for name, code in event_fields.items():
                    ids = sorted(subscribed[code])
                    frame[name] = ids
                    events[name].extend((clock + 1, ident) for ident in ids)
                event_digest.update(digest(frame).encode())
                if PROBE in frame["depart"]:
                    require(departure is None, "duplicate probe departure")
                    departure = clock + 1
                    v = api.vehicle
                    probe_seen = {"route": list(v.getRoute(PROBE)), "class": v.getEmissionClass(PROBE),
                                  "lane": v.getLaneID(PROBE), "x": v.getLanePosition(PROBE),
                                  "charge_wh": float(v.getParameter(PROBE, "device.battery.chargeLevel")),
                                  "maximum_wh": float(v.getParameter(PROBE, "device.battery.capacity")),
                                  "mass_kg": api.vehicletype.getMass(TYPE),
                                  "stationfinder": v.getParameter(PROBE, "has.stationfinder.device")}
                    require(probe_seen["route"] == spec["edges"] and probe_seen["class"] == "Energy/default"
                            and abs(probe_seen["maximum_wh"] - ev["capacity_wh"]) < .002
                            and abs(probe_seen["charge_wh"] - soc * ev["capacity_wh"]) < .002
                            and probe_seen["mass_kg"] == ev["mass_kg"]
                            and probe_seen["stationfinder"] in {"false", "0"}, f"effective probe configuration differs: {probe_seen}")
                if PROBE in frame["arrive"]:
                    arrival = clock + 1
            api.close()
            api = None
            require(process.wait(timeout=15) == 0, "SUMO returned nonzero")
        with gzip.open(attempt / "events.json.gz", "wb") as events_file:
            from dart_ev.incremental.sumo_support import serialize
            events_file.write(serialize(events))
        physical = {"state_hashes": state_hashes, "prefix_hashes": prefix_hashes, "settings": lane_trace,
                    "version": version, "end_s": current, "probe_effective": probe_seen}
        if spec.get("edges"):
            physical |= adjudicate(attempt, spec, ev, config["physics"], soc, departure, arrival, events, at_horizon)
        else:
            physical["status"] = "control"
        names = [file.name for file in sorted(attempt.iterdir()) if file.is_file()]
        payload = {"identity": identity, "started_utc": started, "ended_utc": datetime.now(UTC).isoformat(),
                   "spec": spec, "physical": physical,
                   "files": {f"{attempt.name}/{name}": sha(attempt / name) for name in names}}
        save(manifest_path, payload)
        return payload
    except Exception as error:
        save(attempt / "failure.json", {"type": type(error).__name__, "message": str(error), "clock": current})
        raise
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait(timeout=10)


def adjudicate(attempt, spec, vehicle, limits, soc, departure, arrival, events, at_horizon):
    teleported = any(ident == PROBE for name in ("teleport_start", "teleport_end") for _, ident in events[name])
    if teleported:
        return {"status": "invalid", "reason": "probe teleport", "depart_event_s": departure, "arrival_event_s": arrival}
    if arrival is None:
        require(not any(ident == PROBE for _, ident in events["arrive"]), "arrival event contradiction")
        require(at_horizon and (at_horizon["on_network"] or at_horizon["pending"]),
                "non-arrival without end-of-horizon occupancy or pending evidence")
        if at_horizon["on_network"]:
            trip = exact_trip(attempt / "tripinfo.xml.gz")
            require(number(trip.attrib, "arrival") < 0 and trip.attrib.get("vaporized") == "end",
                    "censored trip lacks end-of-horizon tripinfo evidence")
        return {"status": "censored", "depart_event_s": departure, "arrival_event_s": None, "horizon": at_horizon}
    trip = exact_trip(attempt / "tripinfo.xml.gz")
    driven = [row for row in xml(attempt / "vehroute.xml.gz").findall("vehicle") if row.get("id") == PROBE]
    require(len(driven) == 1 and driven[0].find("route") is not None, "missing realized probe route")
    route = driven[0].find("route").get("edges", "").split()
    require([edge for edge in route if not edge.startswith(":")] == spec["edges"], "realized route differs")
    ticks = read_trace(attempt / "battery.xml.gz")
    depart = number(trip.attrib, "depart")
    end = number(trip.attrib, "arrival")
    seconds = number(trip.attrib, "duration")
    tolerance = limits["clock_tolerance_s"]
    require(abs(departure - depart) <= tolerance and abs(arrival - end) <= tolerance and abs(end-depart-seconds) <= tolerance,
            "physical clock disagreement")
    require(abs(ticks[0].time-depart) <= tolerance and abs(ticks[-1].time-end) <= tolerance, "battery clock disagreement")
    require(trip.attrib.get("vaporized", "") == "", "vehicle was removed")
    require(trip.get("departLane").rsplit("_", 1)[0] == spec["edges"][0]
            and trip.get("arrivalLane").rsplit("_", 1)[0] == spec["edges"][-1], "wrong physical endpoints")
    position_tolerance = limits["endpoint_tolerance_m"]
    require(abs(number(trip.attrib, "departPos") - spec.get("depart_pos", 0)) <= position_tolerance,
            "wrong departure position")
    if "expected_arrival_m" in spec:
        require(abs(number(trip.attrib, "arrivalPos") - spec["expected_arrival_m"]) <= position_tolerance,
                "wrong arrival position")
    energy = reconcile(ticks, trip, soc * vehicle["capacity_wh"], vehicle["capacity_wh"], limits,
                       require_unsaturated=soc == vehicle["reference_soc"])
    minimum_wh = min(soc * vehicle["capacity_wh"], energy["terminal_capacity_wh"], *(tick.capacity_wh for tick in ticks))
    return energy | {"status": "valid", "depart_s": depart, "arrival_s": end, "motion_s": seconds,
                     "request_to_arrival_s": end-spec["request"], "wait_s": depart-spec["request"],
                     "route_length_m": number(trip.attrib, "routeLength"),
                     "depart_lane": trip.get("departLane"), "arrival_lane": trip.get("arrivalLane"),
                     "arrival_pos_m": number(trip.attrib, "arrivalPos"), "battery_ticks": len(ticks),
                     "internal_ticks": sum(t.lane.startswith(":") for t in ticks), "soc": soc,
                     "minimum_wh": minimum_wh}
