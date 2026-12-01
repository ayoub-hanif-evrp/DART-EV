"""Prospective geographic passenger-edge footprint and forecast-agnostic routes."""

from collections import Counter, defaultdict
import heapq
import math
from pathlib import Path
from xml.etree import ElementTree as ET

from dart_ev.incremental.casablanca import _connectors
from dart_ev.incremental.schema import checksum
from dart_ev.incremental.sumo_support import load_sumo


def paths(source, turns, roads, targets, objective="time", penalty=()):
    """Dijkstra over external-edge entries with measured geometric connectors."""
    pending = [(0.0, source)]
    best = {source: 0.0}
    parent = {}
    result = {}
    penalty = set(penalty)
    while pending and len(result) < len(targets):
        value, edge = heapq.heappop(pending)
        if value != best[edge]:
            continue
        if edge in targets:
            route = [edge]
            while route[-1] != source:
                route.append(parent[route[-1]])
            result[edge] = list(reversed(route))
        distance, speed = roads[edge][:2]
        for child, c in turns.get(edge, {}).items():
            cost = distance + c[0] if objective == "distance" else distance / speed + c[1]
            candidate = value + cost * (2.5 if edge in penalty else 1)
            if candidate < best.get(child, math.inf):
                best[child] = candidate
                parent[child] = edge
                heapq.heappush(pending, (candidate, child))
    return result


def _counts(demand):
    count = Counter()
    for _, vehicle in ET.iterparse(demand, events=("end",)):
        if vehicle.tag == "vehicle":
            route = vehicle.find("route")
            if route is not None:
                count.update(route.get("edges", "").split())
            vehicle.clear()
    return count


def study_network(network, demand, baseline, design):
    """Return all passenger movements fully contained in a fixed site-based box."""
    load_sumo()
    import sumolib

    net = sumolib.net.readNet(str(network), withInternal=True)
    stations = []
    for site, row in sorted(baseline["sites"].items()):
        edge = net.getEdge(row["edge"])
        if not edge.allows("passenger"):
            raise ValueError(f"incompatible station approach: {site}")
        positions = {record["dest_pos_m"] for record in baseline["routes"] if record["site"] == site}
        if len(positions) != 1:
            raise ValueError("ambiguous station endpoint")
        point = edge.getShape()[-1]
        stations.append(row | {"site": site, "arrival_pos_m": positions.pop(), "xy": list(point)})
    if len({row["edge"] for row in stations}) != len(stations):
        raise ValueError("geometric site deduplication failed")
    xs, ys = zip(*(row["xy"] for row in stations), strict=True)
    buffer = design["buffer_m"]
    bounds = [min(xs)-buffer, min(ys)-buffer, max(xs)+buffer, max(ys)+buffer]

    def inside(x, y):
        return bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]

    passenger = {edge.getID(): edge for edge in net.getEdges()
                 if not edge.getID().startswith(":") and edge.allows("passenger") and edge.getSpeed() > 0}
    subset = {key: edge for key, edge in passenger.items() if all(inside(*point) for point in edge.getShape())}
    roads = {key: [edge.getLength(), edge.getSpeed(), [list(p) for p in edge.getShape()], edge.getPriority()]
             for key, edge in sorted(subset.items())}
    turns = defaultdict(dict)
    boundary = Counter()
    for source, edge in sorted(subset.items()):
        for other, options in edge.getAllowedOutgoing("passenger").items():
            target = other.getID()
            if target not in subset:
                boundary["outgoing_excluded"] += 1
                continue
            if chain := _connectors(net, source, target, options):
                if not all(all(inside(*p) for p in net.getLane(lane).getShape()) for lane, _, _ in chain):
                    boundary["connector_excluded"] += 1
                    continue
            elif chain is None:
                boundary["connector_illegal"] += 1
                continue
            turns[source][target] = [sum(length for _, length, _ in chain),
                                     sum(length/speed for _, length, speed in chain),
                                     [lane for lane, _, _ in chain]]
        boundary["incoming_external"] += sum(other.getID() not in subset
                                             for other in edge.getIncoming() if not other.getID().startswith(":"))
    targets = {site["edge"] for site in stations}
    reverse = defaultdict(list)
    for source, options in turns.items():
        for target in options:
            reverse[target].append(source)
    common = set(roads)
    for target in targets:
        seen, queue = {target}, [target]
        for node in queue:
            for parent in reverse[node]:
                if parent not in seen:
                    seen.add(parent)
                    queue.append(parent)
        common &= seen
    origins = []
    for fx, fy in design["anchor_fractions"]:
        x = bounds[0]+fx*(bounds[2]-bounds[0])
        y = bounds[1]+fy*(bounds[3]-bounds[1])
        candidates = [key for key in common if roads[key][0] >= 35 and roads[key][1] >= 8
                      and key not in targets and key not in origins]
        origins.append(min(candidates, key=lambda key: (math.dist((x, y), roads[key][2][0]), key)))
    menu = []
    for origin in origins:
        by_time = paths(origin, turns, roads, targets)
        by_short = paths(origin, turns, roads, targets, "distance")
        for site in stations:
            target = site["edge"]
            fastest = by_time[target]
            other = paths(origin, turns, roads, {target}, penalty=fastest[1:-1])[target]
            for name, route in (("fast", fastest), ("distance", by_short[target]), ("alternative", other)):
                travelled = sum(roads[key][0] for key in route[:-1]) + site["arrival_pos_m"]
                travelled += sum(turns[a][b][0] for a, b in zip(route, route[1:]))
                menu.append({"id": f"{origin}:{target}:{name}", "origin": origin, "site": site["site"],
                             "station_edge": target, "kind": name, "edges": route,
                             "arrival_pos_m": site["arrival_pos_m"], "metres": travelled})
    exposure = Counter(key for row in menu if row["kind"] == "fast" for key in row["edges"][1:-1])
    demand_counts = _counts(demand)
    old = {edge for row in baseline["corridors"].values() for edge in row["edges"]}
    corridors = {}
    for name, severity, on, off in (("U1", 3.0, 780, 1290), ("U2", 5.5, 1290, 1920)):
        candidates = []
        for edge, count in exposure.items():
            data = roads[edge]
            if edge in old or key_distance(data[2][0], targets, roads) < 125 or data[1] < 9:
                continue
            suffix = [item for item in turns.get(edge, {}) if item not in old and exposure[item]]
            if not suffix:
                continue
            child = max(suffix, key=lambda item: (min(exposure[item], count), demand_counts[item], item))
            if data[0] + roads[child][0] < 95 or roads[child][1] < 9:
                continue
            candidates.append((min(count, exposure[child]), min(demand_counts[edge], demand_counts[child]),
                               data[0]+roads[child][0], edge, child))
        if not candidates:
            raise ValueError("no eligible prospective held-out event corridor")
        score, volume, length, edge, child = max(candidates)
        old.update((edge, child))
        lanes = [lane.getID() for key in (edge, child) for lane in subset[key].getLanes()
                 if lane.allows("passenger")]
        corridors[name] = {"edges": [edge, child], "lanes": lanes, "on": on, "off": off, "speed": severity,
                           "menu_exposure": score, "reference_archetype_edge_count": volume, "length_m": length}
    return {
        "bounds": bounds, "projection": net.getGeoProj().srs if net.hasGeoProj() else None,
        "full_passenger_roads": len(passenger), "n_roads": len(roads), "n_turns": sum(map(len, turns.values())),
        "boundary": dict(boundary), "roads": roads, "turns": dict(turns), "stations": stations,
        "origins": origins, "routes": menu, "corridors": corridors, "network_sha256": checksum(network),
    }


def key_distance(point, targets, roads):
    return min(math.dist(point, roads[key][2][-1]) for key in targets)
