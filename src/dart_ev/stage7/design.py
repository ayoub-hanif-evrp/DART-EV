"""Geometry-only candidate design, source lineages, and independent draw registry."""

from __future__ import annotations

import csv
import heapq
import math
import random
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import pairwise

from dart_ev.stage7.common import (
    OUTPUT,
    RAW,
    ROOT,
    digest,
    load_sumo,
    read,
    require,
    save,
    sha,
)

OLD_LOCK = ROOT / "results/stage5_1/p4/lock.json"
INVENTORY = ROOT / "datasets/charging_stations/processed/sites_primary_snapped.csv"
OLD_ORIGINS = ("1499543106", "730160329", "1499539057", "1499521291")


def source_paths():
    prior = read(OLD_LOCK)["plan"]
    network = ROOT / prior["network_repository_path"]
    rush = ROOT / prior["source_demand"]
    demand = {"rush_hour": rush, "normal": rush.with_name("normal.rou.xml")}
    require(sha(network) == prior["network_sha256"] and sha(rush) == prior["pinned_source_demand_sha256"],
            "legacy network or rush demand changed")
    return prior, network, demand


def sites():
    with INVENTORY.open(encoding="utf-8", newline="") as stream:
        inventory = [row for row in csv.DictReader(stream) if row["inclusion_primary"] == "True"
                     and "Type 2" in row["connector_types"].split("|")]
    require(len(inventory) >= 3, "Type 2 compatible site inventory is insufficient")
    return {row["canonical_id"]: {"edge": row["snapped_edge"], "name": row["name"], "source": row["source_urls"],
                                  "retrieved": row["retrieved_utc"], "snap_m": float(row["snap_distance_m"]),
                                  "uncertainty_m": float(row["coord_uncertainty_m"])} for row in inventory}


def pathfind(net, origin, targets, metric, costs=None, penalty=()):
    reached, queue, visited = {}, [(0., (origin,))], set()
    penalized = set(penalty)
    while queue and len(reached) < len(targets):
        cost, path = heapq.heappop(queue)
        current = path[-1]
        if current in visited:
            continue
        visited.add(current)
        if current in targets:
            reached[current] = path
        outgoing = net.getEdge(current).getAllowedOutgoing("passenger")
        for edge in outgoing:
            key = edge.getID()
            if key in visited:
                continue
            base = edge.getLength() if metric == "distance" else edge.getLength()/edge.getSpeed()
            if costs is not None:
                base = costs.get(key, base)
            weight = base * (2.2 if key in penalized else 1.)
            heapq.heappush(queue, (cost+weight, (*path, key)))
    return reached


def connection(net, source, target):
    upstream, downstream = net.getEdge(source), net.getEdge(target)
    choices = []
    for turn in upstream.getAllowedOutgoing("passenger").get(downstream, []):
        lane = turn.getViaLaneID()
        chain, visited = [], set()
        while lane and lane not in visited:
            visited.add(lane)
            connector = net.getLane(lane)
            if not connector.allows("passenger"):
                break
            chain.append(connector)
            next_turn = [c for c in connector.getOutgoing() if c.getToLane().getEdge().getID() == target]
            lane = next_turn[0].getViaLaneID() if next_turn else ""
        if not lane:
            metres = sum(component.getLength() for component in chain)
            seconds = sum(component.getLength()/component.getSpeed() for component in chain)
            choices.append((seconds, metres, [component.getID() for component in chain]))
    require(choices, f"illegal passenger transition {source} to {target}")
    return min(choices)


def demand_data(sources):
    traffic, starting = Counter(), Counter()
    for source in sources.values():
        root = ET.parse(source).getroot()
        for vehicle in root.findall("vehicle"):
            edges = vehicle.find("route").attrib["edges"].split()
            traffic.update(set(edges))
            starting[edges[0]] += 1
    return traffic, starting


def xy(net, edge):
    point = net.getEdge(edge).getShape()[0]
    return [float(value) for value in point[:2]]


def route_row(net, site, origin, kind, path):
    internal = [connection(net, first, second) for first, second in pairwise(path)]
    edges = [net.getEdge(key) for key in path]
    return {"route": f"r-{digest((origin, site, path))[:12]}", "site": site, "origin": origin,
            "kind": kind, "edges": list(path), "external_m": sum(e.getLength() for e in edges),
            "internal_m": sum(metres for _, metres, _ in internal),
            "connector_s": [seconds for seconds, _, _ in internal],
            "connector_lanes": [lanes for _, _, lanes in internal],
            "dest_pos_m": edges[-1].getLength(), "junctions": len(internal)}


def corridors(net, routes, traffic, excluded, multilane):
    candidates = {}
    for route in routes:
        path = route["edges"]
        for begin in range(1, len(path)-2):
            length = 0.
            for end in range(begin, min(len(path)-1, begin+12)):
                key = path[end]
                edge = net.getEdge(key)
                if key in excluded or edge.getSpeed() < 7 or (multilane and edge.getLaneNumber() < 2):
                    break
                length += edge.getLength()
                if length > 850:
                    break
                if length >= 400 and end-begin >= 2:
                    span = tuple(path[begin:end+1])
                    count = sum(traffic[e] for e in span)/len(span)
                    if count:
                        candidates[span] = (count, length)
                    break
    options = []
    for span, (volume, length) in candidates.items():
        affected = [route for route in routes if len(set(route["edges"]) & set(span)) >= 2]
        origins = {route["origin"] for route in affected}
        if 2 <= len(affected) <= len(routes)-3 and len(origins) >= 2:
            options.append((span, volume, length, len(origins), len(affected)))
    require(options, "no separated, sufficiently used corridor in geometry/demand screen")
    return sorted(options, key=lambda row: (-row[1], -row[3], -row[4], row[0]))


def plan_geometry(version="screen-v1", alternative=False, previous=None):
    load_sumo()
    from sumolib.net import readNet

    prior, network, demand = source_paths()
    net = readNet(str(network), withInternal=True)
    inventory = sites()
    dest = {row["edge"]: site for site, row in inventory.items()}
    traffic, starting = demand_data(demand)
    origins = list(OLD_ORIGINS)
    new = []
    for edge, count in sorted(starting.items(), key=lambda item: (-item[1], item[0])):
        if len(new) == 2:
            break
        position = xy(net, edge)
        if (edge in dest or net.getEdge(edge).getLength() < 30 or not net.getEdge(edge).allows("passenger")
                or any(math.dist(position, xy(net, other)) < 1200 for other in origins)):
            continue
        reachable = pathfind(net, edge, set(dest), "time")
        if len(reachable) == len(dest) and min(sum(net.getEdge(e).getLength() for e in p) for p in reachable.values()) >= 2700:
            origins.append(edge)
            new.append(edge)
    require(len(new) == 2, "two independent geometry-only test origins unavailable")
    rows = []
    for origin in origins:
        targets = set(dest)
        fastest = pathfind(net, origin, targets, "time")
        shortest = pathfind(net, origin, targets, "distance")
        require(len(fastest) == len(shortest) == len(dest), f"unreachable site at {origin}")
        seen = set()
        for edge in sorted(dest):
            for name, path in (("nominal time", fastest[edge]), ("distance", shortest[edge])):
                if path not in seen:
                    seen.add(path)
                    rows.append(route_row(net, dest[edge], origin, name, path))
        selected = [r for r in rows if r["origin"] == origin]
        if len(selected) < 6:
            edge = max(fastest, key=lambda key: len(fastest[key]))
            base = fastest[edge]
            alternate = pathfind(net, origin, {edge}, "time", penalty=base[3:-3]).get(edge)
            if alternate and alternate not in seen:
                rows.append(route_row(net, dest[edge], origin, "low-overlap alternative", alternate))
    require(24 <= len(rows) <= 36, "geometry menu exceeds panel budget or lacks diversity")
    for row in rows:
        row["heldout_origin"] = row["origin"] in new
    excluded = set(prior["event_edges"])
    first = corridors(net, rows, traffic, excluded, multilane=False)[0]
    options_second = corridors(net, rows, traffic, excluded | set(first[0]), multilane=True)
    if alternative and previous:
        options_second = [option for option in options_second if not set(option[0]) & set(previous["corridors"]["U2"]["edges"])]
    require(options_second, "no separately located lane-capacity intervention")
    second = options_second[0]
    events = {}
    descriptions = {}
    for arm, choice in (("U1", first), ("U2", second)):
        span, volume, length, origin_count, route_count = choice
        if arm == "U1":
            lanes = [lane.getID() for edge in span for lane in net.getEdge(edge).getLanes()]
            speed, on, off = 5.0, 1020, 2400
        else:
            lanes = [net.getEdge(edge).getLane(0).getID() for edge in span]
            speed, on, off = 1.5, 1080, 2280
        events[arm] = [{"lanes": lanes, "speed": speed, "on": on, "off": off}]
        descriptions[arm] = {"edges": list(span), "length_m": length, "source_volume_score": volume,
                             "exposed_routes": route_count, "exposed_origins": origin_count}
    edges = {edge for row in rows for edge in row["edges"]}
    geometry = {}
    for key in sorted(edges):
        edge = net.getEdge(key)
        geometry[key] = {"length_m": edge.getLength(), "speed_mps": edge.getSpeed(),
                         "shape": [list(point[:2]) for point in edge.getShape()]}
    data = {"version": version, "routes": sorted(rows, key=lambda r: r["route"]),
            "geometry": geometry, "events": {"R": [], **events}, "corridors": descriptions,
            "sites": inventory, "origins": {key: xy(net, key) for key in origins}, "heldout_origins": new,
            "network": network.relative_to(ROOT).as_posix(), "network_sha256": sha(network),
            "demands": {key: path.relative_to(ROOT).as_posix() for key,path in demand.items()},
            "demand_sha256": {key: sha(path) for key, path in demand.items()}, "inventory_sha256": sha(INVENTORY)}
    save(OUTPUT / f"geometry-{version}.json", data)
    print(version, len(rows), "routes", origins, "held out", new, descriptions, flush=True)
    return data


def draw_plan(exp):
    counts = {"screen": 2, "engineering": 2, "training": exp["training_draws"],
              "validation": exp["validation_draws"], "test": exp["test_draws"]}
    rows = []
    for split, count in counts.items():
        for offset in range(count):
            base = exp["seed_bases"][split] + 2*offset
            rows.append({"draw": f"{split}-{offset+1:02d}", "split": split, "demand_seed": base,
                         "behavior_seed": base+1, "archetype": "rush_hour" if offset % 2 == 0 else "normal"})
    seeds = [row[key] for row in rows for key in ("demand_seed", "behavior_seed")]
    require(len(set(seeds)) == len(seeds), "draw seeds overlap across splits")
    return rows


def capacity_panel():
    """Reduce the simulator workload by a geometry-only four-route menu."""
    seed = read(OUTPUT / "geometry-screen-v1.json")
    arms = {arm: set(item["edges"]) for arm,item in seed["corridors"].items()}
    routes = []
    for origin in seed["origins"]:
        pool = [route for route in seed["routes"] if route["origin"] == origin]
        core = [route for route in pool if route["kind"] == "nominal time"]
        require(len(core) == 3, "each origin must retain all three nominal site candidates")
        def score(route, core=core):
            path = set(route["edges"])
            sensitivity = sum(len(path & links) >= 2 for links in arms.values())
            nearest_overlap = max(len(path&set(peer["edges"]))/len(path|set(peer["edges"])) for peer in core)
            return (-sensitivity, nearest_overlap, route["route"])
        remaining = [route for route in pool if route not in core]
        routes.extend(core + [min(remaining, key=score)])
    for arm, links in arms.items():
        witnessed = [route for route in routes if len(set(route["edges"])&links) >= 2]
        require(len({row["origin"] for row in witnessed}) >= 2, f"{arm} loses diverse exposure")
        seed["corridors"][arm].update({"exposed_routes":len(witnessed),
                                       "exposed_origins":len({row["origin"] for row in witnessed})})
    edge_ids = {edge for r in routes for edge in r["edges"]}
    edge_ids |= set().union(*arms.values())
    seed["geometry"] = {edge: row for edge,row in seed["geometry"].items() if edge in edge_ids}
    seed["routes"] = sorted(routes, key=lambda row: row["route"])
    seed["version"] = "panel-v2"
    seed["pruning"] = "three nominal sites plus one deterministic exposure/overlap alternative per origin"
    save(OUTPUT / "geometry-panel-v1.json", seed)
    return seed


def prepare_demand(geometry, row, jitter):
    source = ROOT / geometry["demands"][row["archetype"]]
    require(sha(source) == geometry["demand_sha256"][row["archetype"]], "source demand hash changed")
    destination = RAW / "demands" / f"{row['draw']}.rou.xml"
    stamp = destination.with_suffix(".json")
    identity = digest((row, jitter, sha(source)))
    if stamp.is_file():
        saved = read(stamp)
        require(saved["identity"] == identity and saved["sha256"] == sha(destination), "sealed demand differs")
        return saved
    root = ET.parse(source).getroot()
    require(all(item.tag == "vehicle" for item in root), "generated demand requires explicit vehicles")
    rng = random.Random(row["demand_seed"])
    vehicles = sorted(root, key=lambda node: (float(node.attrib["depart"]), node.attrib["id"]))
    ids = [node.attrib["id"] for node in vehicles]
    require(len(set(ids)) == len(ids), "duplicate source demand vehicle")
    for node in vehicles:
        depart = float(node.attrib["depart"])
        shifted = max(0, min(3599, depart+rng.randint(-jitter, jitter)))
        node.attrib["depart"] = f"{shifted:.2f}"
    root[:] = sorted(vehicles, key=lambda node: (float(node.attrib["depart"]), node.attrib["id"]))
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending = destination.with_suffix(".pending")
    ET.ElementTree(root).write(pending, encoding="utf-8", xml_declaration=True)
    pending.replace(destination)
    data = row | {"identity": identity, "file": destination.relative_to(ROOT).as_posix(),
                  "sha256": sha(destination), "vehicle_count": len(ids)}
    save(stamp, data)
    return data
