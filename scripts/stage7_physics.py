"""Generate a deterministic SUMO fixture and validate low-SOC trajectory reuse."""

from __future__ import annotations

import subprocess

from dart_ev.paths import sumo_binary
from dart_ev.stage7.common import OUTPUT, RAW, configuration, require, save, sha
from dart_ev.stage7.energy import first_crossing, read_trace
from dart_ev.stage7.runner import execute


def trace(directory, manifest):
    name = next(name for name in manifest["files"] if name.endswith("/battery.xml.gz"))
    return read_trace(directory / name)


def toy(root):
    root.mkdir(parents=True, exist_ok=True)
    nodes = root / "nodes.xml"
    edges = root / "edges.xml"
    network = root / "fixture.net.xml"
    demand = root / "empty.rou.xml"
    nodes.write_text('<nodes><node id="a" x="0" y="0"/><node id="b" x="340" y="0"/>'
                     '<node id="c" x="440" y="0"/><node id="d" x="440" y="360"/></nodes>', encoding="utf-8")
    edges.write_text('<edges><edge id="in" from="a" to="b" speed="15"/>'
                     '<edge id="bend" from="b" to="c" speed="3"/>'
                     '<edge id="out" from="c" to="d" speed="15"/></edges>', encoding="utf-8")
    demand.write_text("<routes/>", encoding="utf-8")
    netconvert = sumo_binary("netconvert")
    command = [str(netconvert), "--node-files", str(nodes), "--edge-files", str(edges), "--output-file", str(network)]
    if not network.is_file():
        subprocess.run(command, check=True, capture_output=True)
    save(root / "toy-inputs.json", {"network_sha256": sha(network), "demand_sha256": sha(demand), "netconvert": command})
    return network, demand


def compare_trajectory(reference, low, limits):
    require(len(reference) == len(low), "trajectory lengths differ")
    require(all((a.time, a.lane) == (b.time, b.lane) for a, b in zip(reference, low, strict=True)),
            "trajectory clocks or lanes differ")
    spatial = max(abs(a.pos-b.pos) for a, b in zip(reference, low, strict=True))
    speed = max(abs(a.speed-b.speed) for a, b in zip(reference, low, strict=True))
    energy = max(abs((a.gross_wh-a.regen_wh)-(b.gross_wh-b.regen_wh)) for a, b in zip(reference, low, strict=True))
    require(spatial <= limits["trajectory_tolerance_m"] and speed <= limits["trajectory_tolerance_mps"]
            and energy <= limits["xml_absolute_tolerance_wh"], "low SOC changed trajectory or energy")
    return {"position_error_m": spatial, "speed_error_mps": speed, "net_error_wh": energy}


def physics(version="toy-v1"):
    config = configuration()
    ev, limits = config["vehicle"], config["physics"]
    root = (RAW / "engineering" / version).resolve()
    net, demand = toy(root / "inputs")
    base = {"network": str(net), "demand": str(demand), "seed": 714001, "request": 10,
            "end": 260, "state_at": [10], "stop": ["out", 85, 18],
            "edges": ["in", "bend", "out"]}
    control = execute(root / "control", config, {k: v for k, v in base.items() if k != "edges"})
    reference = execute(root / "reference", config, base)
    observed = reference["physical"]
    prefix = trace(root / "reference", reference)
    require(observed["status"] == "valid", "toy reference invalid")
    require(observed["regenerated_wh"] > 0 and observed["internal_ticks"] > 0, "no braking or connector evidence")
    steady = [row.signed_wh for row in prefix if row.speed > 14.9 and abs(row.accel) < 0.001]
    stopped = [row.signed_wh for row in prefix if row.speed == 0 and abs(row.accel) < 0.001 and row.lane.startswith("out")]
    require(len(stopped) >= 10 and all(abs(wh - ev["auxiliary_w"]/3600) < .002 for wh in stopped),
            "stopped load does not match registered auxiliary power")
    require(len(steady) >= 10 and min(steady) > max(stopped), "steady traction does not exceed auxiliary-only load")
    critical = ev["reserve_soc"] + observed["peak_wh"] / ev["capacity_wh"]
    lows = {}
    for label, offset in (("safe", 10), ("unsafe", -10)):
        soc = critical + offset / ev["capacity_wh"]
        witness = execute(root / label, config, base | {"soc": soc})
        physical = witness["physical"]
        samples = trace(root / label, witness)
        difference = compare_trajectory(prefix, samples, limits)
        budget = (soc-ev["reserve_soc"])*ev["capacity_wh"]
        crossing = first_crossing(samples, budget)
        observed_crossing = next((r.time for r in samples if r.capacity_wh < ev["reserve_soc"]*ev["capacity_wh"]), None)
        if crossing is None and physical["net_wh"] > budget:
            crossing = physical["arrival_s"]
        if observed_crossing is None and physical["terminal_capacity_wh"] < ev["reserve_soc"]*ev["capacity_wh"]:
            observed_crossing = physical["arrival_s"]
        require(crossing == observed_crossing and (crossing is None) == (label == "safe"),
                "toy reserve status or crossing time differs")
        require(all(physical[field] == control["physical"][field] for field in ("state_hashes", "prefix_hashes")),
                "toy no-probe predecision state differs")
        lows[label] = physical | difference | {"crossing_s": crossing, "capacity_crossing_s": observed_crossing,
                                             "budget_wh": budget}
    censored = execute(root / "censored", config, base | {"end": 13})["physical"]
    short = execute(root / "short", config, (base | {"edges": ["in"], "arrival_pos": "7",
                    "expected_arrival_m": 7, "stop": None}))["physical"]
    require(censored["status"] == "censored" and short["status"] == "valid", "fixture adjudication failed")
    report = {"status": "PASS_TOY_PHYSICS", "reference": observed, "low_soc": lows, "critical_soc": critical,
              "stopped_wh": stopped, "steady_wh": steady, "censored": censored, "short": short,
              "raw_relative": root.relative_to(RAW).as_posix(), "sumo_processes": 6}
    save(OUTPUT / "toy_physics.json", report)
    print("Toy SUMO physics passed", "peak Wh", observed["peak_wh"], "unsafe crossing", lows["unsafe"]["crossing_s"], flush=True)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="toy-v1")
    args = parser.parse_args()
    physics(args.version)
