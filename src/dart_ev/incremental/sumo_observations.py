"""Measured aggregate and completed-traversal fields from no-probe runs."""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from pathlib import Path

from dart_ev.incremental.sumo_support import require
from dart_ev.incremental.sumo_trace import xml


def output_file(directory, manifest, suffix):
    names = [name for name in manifest["files"] if name.endswith("/" + suffix)]
    require(len(names) == 1, f"missing or repeated {suffix}")
    return Path(directory) / names[0]


def measure(directory, manifest, edges, cutoff, bin_s):
    require(manifest["physical"]["status"] == "control", "forecast observations must have no probe")
    horizon = manifest["physical"]["end_s"]
    with gzip.open(output_file(directory, manifest, "events.json.gz"), "rb") as stream:
        events = json.load(stream)
    teleport = {vid for label in ("teleport_start", "teleport_end") for _, vid in events[label]}
    departures = {vid: time for time, vid in events["depart"]}
    aggregate = defaultdict(dict)
    for interval in xml(output_file(directory, manifest, "edge.xml.gz")).findall("interval"):
        begin, end = (float(interval.get(k)) for k in ("begin", "end"))
        require(end <= horizon, "aggregate interval exceeds control horizon")
        if end - begin != 60:
            continue
        for row in interval.findall("edge"):
            ident = row.get("id")
            weight = float(row.get("sampledSeconds", "0"))
            speed = float(row.get("speed", "-1"))
            if ident in edges and weight > 0 and speed >= 0:
                aggregate[ident][str(int(end))] = [weight, weight*speed]
    traversals = defaultdict(dict)
    snapshots = defaultdict(lambda: [0, 0.])
    for vehicle in xml(output_file(directory, manifest, "vehroute.xml.gz")).findall("vehicle"):
        vid = vehicle.get("id")
        if vid in teleport or vid not in departures or abs(float(vehicle.get("depart", "-100"))-departures[vid]) > 1:
            continue
        route = vehicle.find("route")
        if route is None or "exitTimes" not in route.attrib:
            continue
        path = route.attrib["edges"].split()
        exits = [float(x) for x in route.attrib["exitTimes"].split()]
        ext = [idx for idx, edge in enumerate(path) if not edge.startswith(":")]
        for idx in ext[1:-1]:
            if idx >= len(exits):
                break
            ident, entry, exit_s = path[idx], exits[idx-1], exits[idx]
            if ident not in edges or not (0 <= entry < exit_s <= horizon):
                continue
            duration = exit_s-entry
            point = str(int(entry//bin_s)*bin_s + bin_s//2)
            values = traversals[ident].setdefault(point, [0, 0.])
            values[0] += 1
            values[1] += duration
            if cutoff-300 < exit_s <= cutoff:
                snapshots[ident][0] += 1
                snapshots[ident][1] += duration
    current = {}
    for ident in edges:
        a = [v for end, v in aggregate.get(ident, {}).items() if cutoff-300 < int(end) <= cutoff]
        current[ident] = [sum(v[0] for v in a), sum(v[1] for v in a), *snapshots[ident]]
    return {"horizon_s": horizon, "cutoff_s": cutoff, "current": current, "aggregate_bins": dict(aggregate),
            "entry_profiles": dict(traversals), "teleported_background": len(teleport),
            "observed_ids": {label: len({vid for _, vid in values}) for label, values in events.items()}}
