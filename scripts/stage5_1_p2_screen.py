#!/usr/bin/env python3
"""Freeze a geometry and training-only candidate menu and disruption."""

from __future__ import annotations

import csv
import json
import math
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median

import networkx as nx
import sumolib
import yaml

from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root
from dart_ev.stage5_1.evidence import file_hash, fingerprint, normalized_text_hash, write_json
from dart_ev.traffic.simulate import _scenario_dir


def distance(edge_ids, lengths):
    return math.fsum(lengths[edge] for edge in edge_ids)


def build_graph(net):
    edges = {
        edge.getID(): edge for edge in net.getEdges()
        if edge.getLength() > 0 and edge.getSpeed() > 0 and edge.allows("passenger")
    }
    lengths = {eid: edge.getLength() for eid, edge in edges.items()}
    times = {eid: lengths[eid] / edge.getSpeed() for eid, edge in edges.items()}
    graph = nx.DiGraph()
    graph.add_nodes_from(sorted(edges))
    for eid, edge in sorted(edges.items()):
        for target in sorted(to.getID() for to in edge.getAllowedOutgoing("passenger") if to.getID() in edges):
            graph.add_edge(eid, target, seconds=times[target])
    return graph, edges, lengths, times


def origin_pool(counts, edges, sites, rules):
    positions = {eid: edge.getLane(0).getShape()[0] for eid, edge in edges.items()}
    cells = defaultdict(list)
    near, far = rules["distance_nearest_site_m"]
    for edge_id in counts.keys() & edges.keys() - sites:
        point = positions[edge_id]
        if near <= min(math.dist(point, positions[site]) for site in sites) <= far:
            cells[tuple(math.floor(c / 1250) for c in point)].append(edge_id)
    for values in cells.values():
        values.sort(key=lambda value: (-counts[value], value))
    ranked = sorted(cells, key=lambda cell: (-sum(counts[eid] for eid in cells[cell]), cell))
    pool = [cells[cell][level] for level in range(3) for cell in ranked if level < len(cells[cell])]
    return pool[:rules["geometry_pool_size_max"]], positions


def candidates_for(graph, origin, sites, lengths, times, rules):
    menu = {}
    for site, dest in sorted(sites.items()):
        base = tuple(nx.shortest_path(graph, origin, dest, weight="seconds"))
        base_length, base_time = distance(base, lengths), distance(base, times)
        penalize = set(base[1:-1])
        alternatives = set()
        for multiplier in rules["alternative_penalties"]:
            def penalized(_from, to, data, m=multiplier):
                return data["seconds"] * (m if to in penalize else 1)

            path = tuple(nx.shortest_path(graph, origin, dest, weight=penalized))
            if path == base:
                continue
            shared = distance(set(base) & set(path), lengths)
            combined = distance(set(base) | set(path), lengths)
            if (distance(path, lengths) <= rules["base_alternative_length_ratio_max"] * base_length
                    and distance(path, times) <= rules["alternative_free_flow_time_ratio_max"] * base_time
                    and shared / combined <= rules["alternative_weighted_jaccard_max"]):
                alternatives.add(path)
        menu[site] = [base]
        if alternatives:
            menu[site].append(min(alternatives, key=lambda path: (distance(path, times), path)))
    return menu


def training_bins(raw, cutoffs, training, width):
    tables, sources = [], []
    for draw in training:
        for end in cutoffs:
            directory = raw / f"{draw['id']}_{end}"
            manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
            path = directory / "edge_data.xml"
            measured_hash = file_hash(path)
            identity = manifest["identity"]
            if not (
                manifest["returncode"] == 0 and manifest["error"] is None
                and manifest["effective_seed"] == draw["behavior_seed"]
                and identity["demand_seed"] == draw["demand_seed"]
                and identity["route"] is None and identity["restriction"] is None
                and identity["environment"] == "p2_recurring_training"
                and measured_hash == manifest["outputs"]["edge_data.xml"]
            ):
                raise ValueError(f"unverified training input {directory.name}")
            sums = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
            for interval in ET.parse(path).getroot().findall("interval"):
                if not end - width <= float(interval.get("begin")) < float(interval.get("end")) <= end:
                    continue
                for edge in interval.findall("edge"):
                    count, seconds, speed, waiting = (
                        int(edge.get("entered", 0)), float(edge.get("sampledSeconds", 0)),
                        float(edge.get("speed", 0)), float(edge.get("waitingTime", 0)),
                    )
                    row = sums[edge.get("id")]
                    row[0] += count
                    row[1] += seconds
                    row[2] += seconds * speed
                    row[3] += waiting
            tables.append((draw["id"], end, sums))
            sources.append({"run": directory.name, "cutoff_s": end, "edge_data_sha256": measured_hash,
                            "manifest_sha256": file_hash(directory / "manifest.json"),
                            "wall_s": manifest["wall_s"], "demand_sha256": identity["demand_sha256"],
                            "effective_seed": manifest["effective_seed"]})
    return tables, sources


def segments(menu, times, lengths, minimum_entries, rules):
    low, high = rules["corridor_length_m"]
    required_delay = rules["corridor_nominal_additional_ff_s_min"]
    factor = 1 / rules["corridor_speed_multiplier"] - 1
    threshold = rules["corridor_training_entry_min_per_edge_per_draw_window"]
    valid = set()
    for routes in menu.values():
        for paths in routes.values():
            interior = paths[0][1:-1]
            for first in range(len(interior)):
                total = seconds = 0.0
                for last in range(first, len(interior)):
                    edge = interior[last]
                    if minimum_entries.get(edge, 0) < threshold:
                        break
                    total += lengths[edge]
                    seconds += times[edge]
                    if total > high:
                        break
                    if total >= low and seconds * factor >= required_delay:
                        valid.add(interior[first:last + 1])
    return valid


def affected_kind(site_routes, corridor, lengths, times, rules):
    overlaps = {site: [distance(set(path) & corridor, lengths) for path in paths]
                for site, paths in site_routes.items()}
    high, low = rules["corridor_exposure_min_m"], rules["corridor_avoidance_max_m"]
    if all(max(values) <= low for values in overlaps.values()):
        return "unexposed"
    best_sites = sorted(site_routes, key=lambda site: (distance(site_routes[site][0], times), site))[:2]
    if (sum(min(values) <= low for values in overlaps.values()) >= 2
            and (not rules["require_exposed_free_flow_route_to_top_two_sites"]
                 or any(overlaps[site][0] >= high and min(overlaps[site]) <= low for site in best_sites))
            and any(len(values) == 2 and min(values) <= low and max(values) >= high for values in overlaps.values())):
        return "exposed"
    return "mixed"


def choose_origins(exposure, menu, positions, lengths, rules):
    separation = rules["min_retained_origin_separation_m"]
    max_gap = rules["comparison_origin_max_nearest_network_distance_gap_m"]
    nearest = {origin: min(distance(routes[0], lengths) for routes in sites.values()) for origin, sites in menu.items()}
    by_exposure = {
        label: sorted(origin for origin, kind in exposure.items() if kind == label) for label in ("exposed", "unexposed")
    }
    pairs = {
        label: [p for p in combinations(pool, 2) if math.dist(positions[p[0]], positions[p[1]]) >= separation]
        for label, pool in by_exposure.items()
    }
    pairs["exposed"].sort(key=lambda p: (-math.dist(positions[p[0]], positions[p[1]]), p))
    for first_pair in pairs["exposed"]:
        alternatives = [p for p in pairs["unexposed"]
                        if all(math.dist(positions[left], positions[right]) >= separation for left in first_pair for right in p)]
        def matching_gap(pair):
            return min(max(abs(nearest[left] - nearest[right]) for left, right in zip(first_pair, ordering, strict=True))
                       for ordering in (pair, pair[::-1]))

        alternatives = [pair for pair in alternatives if matching_gap(pair) <= max_gap]
        alternatives.sort(key=lambda p: (matching_gap(p), -min(math.dist(positions[left], positions[right])
                                                               for left in first_pair for right in p), p))
        for second_pair in alternatives:
            four = (*first_pair, *second_pair)
            remaining = sorted((o for o in exposure if exposure[o] != "mixed" and o not in four),
                               key=lambda o: (-min(math.dist(positions[o], positions[p]) for p in four), o))
            for fifth in remaining:
                selected = (*four, fifth)
                if min(math.dist(positions[fifth], positions[other]) for other in four) < separation:
                    break
                near_lengths = [nearest[o] for o in selected]
                if min(near_lengths) <= 3000 < max(near_lengths):
                    return selected
    return None


def corridor_selection(menu, tables, source_routes, positions, lengths, times, rules):
    observed_edges = set().union(*(set(rows) for _, _, rows in tables))
    minimum = {edge: min(rows[edge][0] if edge in rows else 0 for _, _, rows in tables) for edge in observed_edges}
    by_edge = defaultdict(list)
    for path in source_routes:
        for index, edge in enumerate(path):
            by_edge[edge].append((path, index))
    candidates = segments(menu, times, lengths, minimum, rules)
    screened = []
    cap_ratio = rules["corridor_speed_multiplier"]
    headroom_pass = 0
    for corridor in sorted(candidates):
        demand = sum(path[index:index + len(corridor)] == corridor for path, index in by_edge[corridor[0]])
        if demand < rules["corridor_demand_contiguous_routes_min"]:
            continue
        support = []
        for draw, end, rows in tables:
            included = [rows[edge] for edge in corridor]
            seconds = sum(row[1] for row in included)
            capped_delay = 0.0
            for edge, row in zip(corridor, included, strict=True):
                mean_speed = max(0.5, row[2] / row[1])
                posted_cap = lengths[edge] / times[edge] * cap_ratio
                capped_delay += max(0.0, lengths[edge] / posted_cap - lengths[edge] / mean_speed)
            support.append({"draw": draw, "cutoff_s": end, "entries_first": included[0][0],
                            "entries_last": included[-1][0], "minimum_link_entries": min(row[0] for row in included),
                            "vehicle_seconds": seconds, "weighted_speed_mps": sum(row[2] for row in included) / seconds,
                            "halting_seconds_share": sum(row[3] for row in included) / seconds,
                            "posted_cap_headroom_s": capped_delay})
        cutoff_counts = Counter(row["cutoff_s"] for row in support if row["posted_cap_headroom_s"] >=
                                rules["min_posted_cap_headroom_s"])
        if any(cutoff_counts[cutoff] < rules["min_headroom_draws_per_window"] for _, cutoff, _ in tables):
            continue
        headroom_pass += 1
        exposure = {origin: affected_kind(routes, set(corridor), lengths, times, rules) for origin, routes in menu.items()}
        counts = Counter(exposure.values())
        if min(counts["exposed"], counts["unexposed"]) < 2:
            continue
        exposure_fit = choose_origins(exposure, menu, positions, lengths, rules)
        if exposure_fit is None:
            continue
        screened.append(({
            "edges": list(corridor), "length_m": distance(corridor, lengths), "source_contiguous_routes": demand,
            "nominal_free_flow_delta_s": distance(corridor, times) * (1 / rules["corridor_speed_multiplier"] - 1),
            "min_training_edge_entries": min(row["minimum_link_entries"] for row in support),
            "training_halted_share_median": median(row["halting_seconds_share"] for row in support),
            "eligible_origin_counts": dict(counts), "support": support,
        }, exposure_fit, exposure))
    screened.sort(key=lambda item: (-item[0]["min_training_edge_entries"], -item[0]["source_contiguous_routes"],
                                    item[0]["training_halted_share_median"], item[0]["edges"]))
    print(f"Geometry/support segments {len(candidates)}; cap headroom passes {headroom_pass}; "
          f"qualifying exposure panels {len(screened)}", flush=True)
    if not screened:
        raise ValueError("no disruption clears the training usage, route diversity and spatial design screen")
    return screened, candidates, headroom_pass


def build_design(root: Path) -> dict:
    config = root / "configs/stage5_1_p2.yaml"
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    amendment = root / "configs/stage5_1_p2_screen.yaml"
    rules = {**cfg["screening"], **yaml.safe_load(amendment.read_text(encoding="utf-8"))}
    sites = cfg["vehicle"]["site_edges"]
    source = _scenario_dir().parent / "routes/rush_hour.rou.xml"
    routes = [tuple(row.get("edges").split()) for row in ET.parse(source).getroot().findall("vehicle/route")]
    net = sumolib.net.readNet(str(load_net_path()))
    graph, edges, lengths, times = build_graph(net)
    pool, positions = origin_pool(Counter(path[0] for path in routes), edges, set(sites.values()), rules)
    menu, exclusions = {}, Counter()
    for origin in pool:
        try:
            values = candidates_for(graph, origin, sites, lengths, times, rules)
        except nx.NetworkXNoPath:
            exclusions["one_or_more_sites_unreachable"] += 1
            continue
        if sum(len(paths) == 2 for paths in values.values()) < 2:
            exclusions["fewer_than_two_sites_with_alternatives"] += 1
            continue
        interval = rules["distance_nearest_site_m"]
        nearest = min(distance(paths[0], lengths) for paths in values.values())
        if not interval[0] <= nearest <= interval[1]:
            exclusions["outside_network_distance_band"] += 1
            continue
        menu[origin] = values
    print(f"Geometry pool {len(pool)}; {len(menu)} passed candidate rules; exclusions {dict(exclusions)}", flush=True)
    raw = root / "results/stage5_1/raw/p2-design-v1/training"
    latency, width = (cfg["execution"][key] for key in ("latency_s", "observation_s"))
    tables, sources = training_bins(raw, [time - latency for time in cfg["execution"]["decision_s"]],
                                    cfg["demand"]["training"], width)
    screened, screened_segments, headroom_pass = corridor_selection(menu, tables, routes, positions, lengths, times, rules)
    chosen, origins, exposure = screened[0]
    corridor = set(chosen["edges"])
    final = []
    for index, origin in enumerate(origins):
        slots = 6 if index < 3 else 5
        values = menu[origin]
        if sum(map(len, values.values())) > slots:
            for site in sorted(values, reverse=True):
                if len(values[site]) < 2:
                    continue
                pruned = dict(values, **{site: values[site][:1]})
                if affected_kind(pruned, corridor, lengths, times, rules) == exposure[origin]:
                    values = pruned
                    break
        route_meta = []
        for site, paths in sorted(values.items()):
            for ordinal, path in enumerate(paths):
                path_length = distance(path, lengths)
                route_meta.append({
                    "site_id": site, "kind": "free_flow" if ordinal == 0 else "geometry_alternative",
                    "edges": list(path), "path_hash": fingerprint(list(path)), "external_distance_m": path_length,
                    "corridor_overlap_m": distance(set(path) & corridor, lengths),
                    "modeled_critical_soc": cfg["vehicle"]["reserve_soc"] + path_length / 1000
                    * cfg["vehicle"]["alpha_kwh_per_km"] / cfg["vehicle"]["usable_capacity_kwh"],
                })
        final.append({"origin_edge": origin, "exposure": exposure[origin],
                      "longitude_latitude": list(net.convertXY2LonLat(*positions[origin])),
                      "nearest_site_network_m": min(distance(paths[0], lengths) for paths in values.values()),
                      "routes": route_meta})
    routes_total = sum(len(origin["routes"]) for origin in final)
    if routes_total > cfg["budget"]["proposed_max_candidate_routes_total"]:
        raise ValueError("the route slots do not meet the proposed budget")
    comparison_paths = [
        tuple(row["edges"]) for origin in final if origin["exposure"] == "unexposed" for row in origin["routes"]
        if row["kind"] == "free_flow"
    ]
    subpaths = {segment for segment in screened_segments if not set(segment) & corridor
                and any(any(path[i:i + len(segment)] == segment for i in range(len(path))) for path in comparison_paths)}
    comparison_segment = min(subpaths, key=lambda segment: (abs(distance(segment, lengths) - chosen["length_m"]), segment),
                             default=None)
    if comparison_segment is None:
        raise ValueError("no disjoint reference corridor meets the training traffic support screen")
    return {
        "status": "PROPOSED_FOR_P3_REVIEW", "training_only": True, "geometry_pool": len(pool),
        "eligible_origins": len(menu), "origin_exclusions": dict(exclusions), "qualifying_corridors": len(screened),
        "corridors_with_cap_headroom": headroom_pass,
        "unexposed_reference_corridor": {"edges": list(comparison_segment), "length_m": distance(comparison_segment, lengths)},
        "corridor": chosen,
        "next_ranked_corridors": [
            {key: value for key, value in row.items() if key != "support"} for row, _, _ in screened[1:6]
        ],
        "origins": final, "candidate_route_count": routes_total, "training_sources": sources,
        "training_design_inputs": json.loads((raw / "training_inputs.json").read_text(encoding="utf-8")),
        "config_sha256": normalized_text_hash(config), "screen_amendment_sha256": normalized_text_hash(amendment),
        "network_sha256": file_hash(load_net_path()), "source_demand_sha256": file_hash(source),
    }


def main():
    root = project_root()
    out = root / "results/stage5_1/p2"
    out.mkdir(parents=True, exist_ok=True)
    result = build_design(root)
    write_json(out / "candidate_design.json", result)
    with (out / "training_corridor_support.csv").open("w", encoding="utf-8", newline="") as stream:
        fields = list(result["corridor"]["support"][0])
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(result["corridor"]["support"])
    print(f"Selected {len(result['origins'])} origins and {result['candidate_route_count']} routes", flush=True)


if __name__ == "__main__":
    main()
