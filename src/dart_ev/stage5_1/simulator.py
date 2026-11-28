"""One explicitly seeded, step-instrumented SUMO realization per process."""

from __future__ import annotations

import json
import hashlib
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Timer

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.probes import _vtype_xml
from dart_ev.paths import sumo_binary

from .evidence import (
    PhysicalRoute, canonical_json, exact_trip, execution_identity, file_hash, fingerprint, normalized_text_hash,
    unique_xml, verified_events, verified_manifest, write_json,
)
from .outcomes import probe_outcome

PROBE_ID = "stage5_1_probe"
RAW_OUTPUTS = (
    "run.sumocfg", "additional.xml", "tripinfo.xml", "vehroute.xml", "edge_data.xml",
    "events.jsonl", "samples.json", "stdout.log", "stderr.log",
)


@dataclass(frozen=True)
class Restriction:
    edge: str
    multiplier: float
    start_s: int
    end_s: int


@dataclass(frozen=True)
class CorridorRestriction:
    """An explicit list of lanes from the frozen P2 geometry."""

    start_s: int
    end_s: int
    multiplier: float
    lane_ids: tuple[str, ...]


@dataclass(frozen=True)
class RunSpec:
    directory: Path
    net: Path
    demand: Path
    demand_seed: int
    behavior_seed: int
    environment: str
    decision_s: int
    horizon_s: int
    monitor_edges: tuple[str, ...]
    checkpoints: tuple[int, ...] = ()
    restriction: Restriction | CorridorRestriction | None = None
    probe: PhysicalRoute | None = None
    restore: Path | None = None
    save: bool = False
    teleport_seconds: int = 300
    probe_depart_lane: str = "best"
    dense_trace: bool = False
    edge_period_s: int | None = None
    lane_data_edges: tuple[str, ...] = ()
    observed_speed_limits: tuple[tuple[str, float], ...] = ()
    exposure_edges: tuple[str, ...] = ()
    diagnostic_edges: tuple[str, ...] = ()
    reduced_stochasticity: bool = False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _relative(path: Path, directory: Path) -> str:
    return Path(os.path.relpath(path.resolve(), directory.resolve())).as_posix()


def _configuration(spec: RunSpec, config: dict, profile_xml: str) -> tuple[bytes, bytes]:
    def xml(root):
        ET.indent(root)
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)

    add = ET.Element("additional")
    profile = ET.fromstring(profile_xml)
    if spec.reduced_stochasticity:
        settings = {"carFollowModel": "Krauss", "sigma": "0", "speedFactor": "1", "speedDev": "0"}
        ET.SubElement(add, "vType", {"id": "DEFAULT_VEHTYPE", **settings})
        profile.attrib.update(settings)
    add.append(profile)
    ET.SubElement(add, "edgeData", {
        "id": "monitored", "file": "edge_data.xml", "period": str(spec.edge_period_s or config["bin_s"]),
        "edges": " ".join(spec.monitor_edges), "excludeEmpty": "true",
    })
    if spec.lane_data_edges:
        ET.SubElement(add, "laneData", {
            "id": "monitored_lanes", "file": "lane_data.xml", "period": str(spec.edge_period_s or config["bin_s"]),
            "edges": " ".join(spec.lane_data_edges), "excludeEmpty": "true",
        })
    options = {
        "input": {"net-file": _relative(spec.net, spec.directory), "route-files": _relative(spec.demand, spec.directory),
                  "additional-files": "additional.xml"},
        "time": {"begin": spec.decision_s if spec.restore else 0, "end": spec.horizon_s, "step-length": config["step_s"]},
        "processing": {"threads": config["threads"], "route-steps": 0, "time-to-teleport": spec.teleport_seconds},
        "output": {
            "precision": 9, "tripinfo-output": "tripinfo.xml", "tripinfo-output.write-undeparted": "true",
            "tripinfo-output.write-unfinished": "true", "vehroute-output": "vehroute.xml",
            "vehroute-output.exit-times": "true", "vehroute-output.internal": "true",
            "vehroute-output.write-unfinished": "true",
        },
        "random_number": {"seed": spec.behavior_seed},
        "report": {"no-step-log": "true", "no-warnings": "false"},
        "state": {"save-state.rng": "true", "save-state.precision": config["state_precision"]},
    }
    if spec.restore:
        options["input"]["load-state"] = _relative(spec.restore, spec.directory)
    root = ET.Element("configuration")
    for namespace, fields in options.items():
        section = ET.SubElement(root, namespace)
        for key, value in fields.items():
            ET.SubElement(section, key, {"value": str(value)})
    return xml(root), xml(add)


def _vehicle_state(api, vehicle_id: str) -> dict:
    vehicle = api.vehicle
    return {
        "edge": vehicle.getRoadID(vehicle_id), "lane": vehicle.getLaneID(vehicle_id),
        "position_m": vehicle.getLanePosition(vehicle_id), "xy_m": list(vehicle.getPosition(vehicle_id)),
        "speed_mps": vehicle.getSpeed(vehicle_id), "route": list(vehicle.getRoute(vehicle_id)),
        "route_index": vehicle.getRouteIndex(vehicle_id),
    }


def _observable_state(api, lanes: dict[str, float], event_active: bool) -> dict:
    return {
        "time_s": api.simulation.getTime(),
        "vehicles": {vid: _vehicle_state(api, vid) for vid in sorted(api.vehicle.getIDList())},
        "signals": {
            sid: [api.trafficlight.getRedYellowGreenState(sid), api.trafficlight.getPhase(sid),
                  api.trafficlight.getNextSwitch(sid), api.trafficlight.getProgram(sid)]
            for sid in sorted(api.trafficlight.getIDList())
        },
        "pending": sorted(api.simulation.getPendingVehicles()),
        "restrictions": {
            lane: [api.lane.getMaxSpeed(lane), sorted(api.lane.getAllowed(lane)), sorted(api.lane.getDisallowed(lane))]
            for lane in lanes
        },
        "restriction_active": event_active,
    }


def _lanes(api, edge: str) -> list[str]:
    return [f"{edge}_{index}" for index in range(api.edge.getLaneNumber(edge))]


def _collect(api, spec: RunSpec, config: dict, trip_profile: str, events_stream, check_budget) -> dict:
    import traci.constants as constants

    simulation = api.simulation
    start = int(simulation.getTime())
    fields = {
        "departed": constants.VAR_DEPARTED_VEHICLES_IDS, "arrived": constants.VAR_ARRIVED_VEHICLES_IDS,
        "teleport_start": constants.VAR_TELEPORT_STARTING_VEHICLES_IDS,
        "teleport_end": constants.VAR_TELEPORT_ENDING_VEHICLES_IDS,
    }
    simulation.subscribe(list(fields.values()))
    restriction = spec.restriction
    restrictions = {}
    if isinstance(restriction, CorridorRestriction):
        restrictions = {lane: api.lane.getMaxSpeed(lane) for lane in restriction.lane_ids}
    elif isinstance(restriction, Restriction):
        restrictions = {lane: api.lane.getMaxSpeed(lane) for lane in _lanes(api, restriction.edge)}
    observed_limits = dict(spec.observed_speed_limits)
    permitted = {}
    if observed_limits:
        if any(abs(api.lane.getMaxSpeed(lane) - speed) > 1e-6 for lane, speed in observed_limits.items()):
            raise ValueError("actual posted lane speed differs from frozen geometry")
        if isinstance(restriction, CorridorRestriction) and set(restrictions) != set(observed_limits):
            raise ValueError("intervention lanes differ from frozen observed lanes")
        permitted = {
            lane: [sorted(api.lane.getAllowed(lane)), sorted(api.lane.getDisallowed(lane))] for lane in observed_limits
        }
        for lane in observed_limits:
            api.lane.subscribe(lane, [constants.VAR_MAXSPEED])
    event_active = bool(restriction and restriction.start_s <= start < restriction.end_s)
    if event_active:
        for lane, speed in restrictions.items():
            api.lane.setMaxSpeed(lane, speed * restriction.multiplier)

    observations: dict = {
        "start_s": start, "end_s": spec.horizon_s, "states": {}, "probe_trace": [], "traffic_trace": [],
        "endpoint_lanes": {}, "interventions": [], "dense_vehicle_trace": [],
    }
    if observed_limits:
        observations["monitored_lane_ids"] = list(observed_limits)
        observations["lane_permission_snapshots"] = {}
        observations["lane_speed_trace"] = []
    if spec.probe:
        for edge in (spec.probe.edges[0], spec.probe.edges[-1]):
            for lane in _lanes(api, edge):
                observations["endpoint_lanes"][lane] = api.lane.getLength(lane)
    if spec.reduced_stochasticity:
        observations["reduced_vehicle_type_settings"] = {}
        for type_id in ("DEFAULT_VEHTYPE", trip_profile):
            values = [api.vehicletype.getImperfection(type_id), api.vehicletype.getSpeedFactor(type_id),
                      api.vehicletype.getSpeedDeviation(type_id)]
            if values != [0, 1, 0]:
                raise ValueError(f"unexpected reduced-stochasticity type settings for {type_id}")
            observations["reduced_vehicle_type_settings"][type_id] = values
    if spec.exposure_edges:
        observations["probe_exposure_steps"] = []
    if spec.diagnostic_edges:
        observations["local_diagnostic_steps"] = []
        variables = [constants.LAST_STEP_VEHICLE_ID_LIST, constants.LAST_STEP_VEHICLE_HALTING_NUMBER,
                     constants.LAST_STEP_MEAN_SPEED]
    capture = {start, spec.decision_s, spec.horizon_s, *spec.checkpoints}
    probe_vars = (constants.VAR_ROAD_ID, constants.VAR_LANE_ID, constants.VAR_LANEPOSITION, constants.VAR_SPEED)
    step_s = config["step_s"]
    for sec in range(start, spec.horizon_s + 1, step_s):
        check_budget()
        if restriction and sec in (restriction.start_s, restriction.end_s):
            event_active = sec == restriction.start_s
            for lane, speed in restrictions.items():
                api.lane.setMaxSpeed(lane, speed * restriction.multiplier if event_active else speed)
            observations["interventions"].append({
                "t": sec, "active": event_active, "lanes": {lane: api.lane.getMaxSpeed(lane) for lane in restrictions},
            })
        if sec in capture:
            observations["states"][str(sec)] = _observable_state(api, observed_limits or restrictions, event_active)
            if observed_limits:
                permissions = {lane: values[1:] for lane, values in observations["states"][str(sec)]["restrictions"].items()}
                if permissions != permitted:
                    raise ValueError("intervention changed passenger lane permissions")
                observations["lane_permission_snapshots"][str(sec)] = permissions
        if sec == spec.decision_s:
            for edge in spec.diagnostic_edges:
                api.edge.subscribe(edge, variables)
            if spec.save:
                simulation.saveState(str(spec.directory / "state.xml.gz"))
            if spec.probe:
                api.route.add(PROBE_ID, spec.probe.edges)
                api.vehicle.add(
                    PROBE_ID, PROBE_ID, typeID=trip_profile, depart=str(sec), departLane=spec.probe_depart_lane,
                    departPos=str(spec.probe.depart_pos_m), departSpeed="0",
                    arrivalPos="max" if spec.probe.arrival_pos == "end" else str(spec.probe.arrival_pos),
                )
        if spec.diagnostic_edges and sec == spec.decision_s + 300:
            for edge in spec.diagnostic_edges:
                api.edge.unsubscribe(edge)
        if sec == spec.horizon_s:
            break
        api.simulationStep()
        after = sec + step_s
        if simulation.getTime() != after:
            raise ValueError("SUMO clock did not advance one full step")
        values = simulation.getSubscriptionResults()
        frame = {"t": after, **{key: sorted(values[code]) for key, code in fields.items()}}
        events_stream.write(canonical_json(frame) + "\n")
        if PROBE_ID in frame["departed"]:
            api.vehicle.subscribe(PROBE_ID, probe_vars)
        diagnostic = bool(spec.diagnostic_edges and spec.decision_s < after <= spec.decision_s + 300)
        leader = None
        if state := api.vehicle.getSubscriptionResults(PROBE_ID):
            edge = state[constants.VAR_ROAD_ID]
            if edge:
                observations["probe_trace"].append({
                    "t": after, "edge": edge, "lane": state[constants.VAR_LANE_ID],
                    "position_m": state[constants.VAR_LANEPOSITION], "speed_mps": state[constants.VAR_SPEED],
                })
                if edge in spec.exposure_edges or diagnostic:
                    leader = api.vehicle.getLeader(PROBE_ID, 150)
                if edge in spec.exposure_edges:
                    observations["probe_exposure_steps"].append({
                        "t": after, "edge": edge, "probe_mps": state[constants.VAR_SPEED], "leader": leader,
                        "halted_vehicles": api.edge.getLastStepHaltingNumber(edge),
                        "vehicles": api.edge.getLastStepVehicleNumber(edge), "mean_speed_mps": api.edge.getLastStepMeanSpeed(edge),
                    })
        if diagnostic:
            local_rows = api.edge.getAllSubscriptionResults()
            observations["local_diagnostic_steps"].append({
                "t": after, "probe_leader": leader,
                "edges": {edge: [sorted(values[constants.LAST_STEP_VEHICLE_ID_LIST]),
                                 values[constants.LAST_STEP_VEHICLE_HALTING_NUMBER],
                                 values[constants.LAST_STEP_MEAN_SPEED]]
                          for edge, values in sorted(local_rows.items())},
            })
        if spec.dense_trace:
            observations["dense_vehicle_trace"].append({
                "t": after,
                "vehicles": {vid: _vehicle_state(api, vid) for vid in sorted(api.vehicle.getIDList())},
                "signals": {sid: api.trafficlight.getRedYellowGreenState(sid)
                            for sid in sorted(api.trafficlight.getIDList())},
            })
        if observed_limits:
            subscriptions = api.lane.getAllSubscriptionResults()
            values = [subscriptions[lane][constants.VAR_MAXSPEED] for lane in observed_limits]
            factor = restriction.multiplier if event_active else 1.0
            if any(abs(actual - nominal * factor) > 1e-6
                   for actual, nominal in zip(values, observed_limits.values(), strict=True)):
                raise ValueError(f"actual corridor lane speed deviates during step {sec}")
            observations["lane_speed_trace"].append({"t": after, "speed_mps": values})
        if isinstance(restriction, Restriction):
            observations["traffic_trace"].append({
                "t": after, "edge": restriction.edge,
                "n": api.edge.getLastStepVehicleNumber(restriction.edge),
                "speed_mps": api.edge.getLastStepMeanSpeed(restriction.edge),
                "halted": api.edge.getLastStepHaltingNumber(restriction.edge),
            })
    return observations


def run(spec: RunSpec, config: dict, vehicle_config: dict, *, version: str, protocol_hash: str,
        stop: Event | None = None) -> dict:
    import traci
    from sumolib.miscutils import getFreeSocketPort

    if type(spec.behavior_seed) is not int or type(spec.demand_seed) is not int:
        raise ValueError("both demand and behavior seeds must be explicit integers")
    binary = sumo_binary()
    if binary is None:
        raise RuntimeError("SUMO unavailable")
    profile = vehicle_config["profile"]
    profile_xml = _vtype_xml(profile, load_profiles()["profiles"][profile])
    cfg_bytes, additional_bytes = _configuration(spec, config, profile_xml)
    identity = execution_identity({
        "protocol_hash": protocol_hash, "version": version, "environment": spec.environment,
        "demand_seed": spec.demand_seed, "behavior_seed": spec.behavior_seed,
        "demand_sha256": file_hash(spec.demand), "network_sha256": file_hash(spec.net),
        "binary_sha256": file_hash(binary), "sumo_version": str(config["sumo_version"]),
        "runner_sha256": normalized_text_hash(Path(__file__)),
        "state_sha256": file_hash(spec.restore) if spec.restore else None,
        "configuration_sha256": hashlib.sha256(cfg_bytes).hexdigest(),
        "additional_sha256": hashlib.sha256(additional_bytes).hexdigest(),
        "vehicle_and_surrogate_sha256": fingerprint(vehicle_config),
        "decision_s": spec.decision_s, "horizon_s": spec.horizon_s,
        "restriction": json.loads(canonical_json(vars(spec.restriction))) if spec.restriction else None,
        "probe_depart_lane": spec.probe_depart_lane, "checkpoints": list(spec.checkpoints),
        "save_state": spec.save, "dense_trace": spec.dense_trace,
        **({"exposure_edges": list(spec.exposure_edges)} if spec.exposure_edges else {}),
        **({"diagnostic_edges": list(spec.diagnostic_edges)} if spec.diagnostic_edges else {}),
        **({"reduced_stochasticity": True} if spec.reduced_stochasticity else {}),
        **({"observed_speed_limits": [list(lane) for lane in spec.observed_speed_limits]} if spec.observed_speed_limits else {}),
    }, spec.probe)
    directory = spec.directory
    required = RAW_OUTPUTS + (("state.xml.gz",) if spec.save else ()) + (("lane_data.xml",) if spec.lane_data_edges else ())
    if (directory / "manifest.json").is_file():
        verified_manifest(directory, identity, required)
    else:
        directory.mkdir(parents=True, exist_ok=False)
        (directory / "run.sumocfg").write_bytes(cfg_bytes)
        (directory / "additional.xml").write_bytes(additional_bytes)
        port = getFreeSocketPort()
        cmd = [str(binary), "-c", "run.sumocfg", "--seed", str(spec.behavior_seed), "--remote-port", str(port)]
        started = _now()
        elapsed = time.monotonic()
        effective_seed = None
        actual_version = None
        error = None
        process = None
        monitor = None
        api = None
        try:
            with (
                (directory / "stdout.log").open("wb") as stdout,
                (directory / "stderr.log").open("wb") as stderr,
                (directory / "events.jsonl").open("w", encoding="utf-8", newline="\n") as events_stream,
            ):
                process = subprocess.Popen(
                    cmd, cwd=directory, stdout=stdout, stderr=stderr,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                monitor = Timer(config["process_timeout_s"], process.kill)
                monitor.daemon = True
                monitor.start()
                api = traci.connect(port=port, proc=process, numRetries=60, waitBetweenRetries=0.2)
                traci_version, banner = api.getVersion()
                actual_version = banner.split()[-1]
                effective_seed = int(api.simulation.getOption("seed"))
                if effective_seed != spec.behavior_seed or actual_version != str(config["sumo_version"]):
                    raise ValueError("effective SUMO seed or binary version differs from frozen specification")
                def check_budget():
                    if stop is not None and stop.is_set():
                        raise RuntimeError("attempt resource stop")

                samples = _collect(api, spec, config, f"ev_{profile}", events_stream, check_budget)
                write_json(directory / "samples.json", samples)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        finally:
            if api is not None:
                try:
                    api.close(wait=False)
                except Exception as exc:
                    error = error or f"{type(exc).__name__}: {exc}"
            if process is not None:
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                    error = error or "SUMO failed to exit after collection"
            if monitor is not None:
                monitor.cancel()
            outputs = {name: file_hash(directory / name) for name in required if (directory / name).is_file()}
            write_json(directory / "manifest.json", {
                "identity": identity, "execution_id": fingerprint(identity), "argv": cmd,
                "configuration_sha256": identity["configuration_sha256"],
                "effective_seed": effective_seed, "sumo_version": actual_version,
                "traci_protocol": traci_version if actual_version is not None else None,
                "started_utc": started, "ended_utc": _now(), "wall_s": time.monotonic() - elapsed,
                "returncode": process.returncode if process else None, "error": error, "outputs": outputs,
            })
    manifest = verified_manifest(directory, identity, required)
    samples = json.loads((directory / "samples.json").read_text(encoding="utf-8"))
    rows = [json.loads(row) for row in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    events = verified_events(rows, samples["start_s"], spec.horizon_s, config["step_s"])
    outcome = None
    if spec.probe:
        trip = exact_trip(directory / "tripinfo.xml", PROBE_ID)
        vehicle = unique_xml(directory / "vehroute.xml", "routes", "vehicle").get(PROBE_ID)
        state = samples["states"][str(spec.horizon_s)]
        outcome = probe_outcome(
            PROBE_ID, spec.probe, trip, vehicle, events, requested_s=spec.decision_s, horizon_s=spec.horizon_s,
            clock_tolerance_s=config["clock_tolerance_s"], endpoint_tolerance_m=config["endpoint_tolerance_m"],
            endpoint_lanes=samples["endpoint_lanes"], at_horizon=set(state["vehicles"]) | set(state["pending"]),
            trace=samples["probe_trace"],
        )
        outcome.update({"execution_id": manifest["execution_id"], "path_hash": spec.probe.path_hash})
    return {"manifest": manifest, "outcome": outcome}
