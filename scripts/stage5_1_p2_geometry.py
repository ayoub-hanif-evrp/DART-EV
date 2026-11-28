#!/usr/bin/env python3
"""Check the sealed candidate routes and export only network geometry."""

from __future__ import annotations

import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

import sumolib
import yaml

from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root
from dart_ev.stage5_1.evidence import file_hash, fingerprint, write_json


def verify_geometry(root: Path) -> dict:
    p2 = root / "results/stage5_1/p2"
    design = json.loads((p2 / "candidate_design.json").read_text(encoding="utf-8"))
    cfg = yaml.safe_load((root / "configs/stage5_1_p2.yaml").read_text(encoding="utf-8"))
    rule = cfg["screening"]
    net_path = load_net_path()
    if file_hash(net_path) != design["network_sha256"]:
        raise ValueError("network checksum does not match sealed design")
    network = sumolib.net.readNet(str(net_path), withInternal=True)
    event = design["corridor"]["edges"]
    references = design["unexposed_reference_corridor"]["edges"]

    def lane_cost(chain):
        lanes = [network.getLane(lane) for lane in chain]
        return math.fsum(lane.getLength() / lane.getSpeed() for lane in lanes)

    def reach(via, destination, visited):
        if not via:
            return ()
        if via in visited:
            return None
        lane = network.getLane(via)
        if not lane.getEdge().getID().startswith(":") or not lane.allows("passenger") or lane.getSpeed() <= 0:
            return None
        options = []
        for link in lane.getOutgoing():
            target = link.getToLane()
            if not link.allows("passenger") or not target.allows("passenger"):
                continue
            following = link.getViaLaneID()
            if target.getID() == destination and not following:
                options.append((via,))
            elif following or target.getEdge().getID().startswith(":"):
                rest = reach(following or target.getID(), destination, visited | {via})
                if rest is not None:
                    options.append((via, *rest))
        return min(options, key=lambda chain: (lane_cost(chain), chain), default=None)

    @lru_cache
    def movement(origin, destination):
        nxt = network.getEdge(destination)
        choices = network.getEdge(origin).getAllowedOutgoing("passenger").get(nxt, [])
        paths = []
        for turn in choices:
            chain = reach(turn.getViaLaneID(), turn.getToLane().getID(), set())
            if chain is not None:
                paths.append(chain)
        if not paths:
            raise ValueError(f"no resolvable passenger turn {origin} -> {destination}")
        chain = min(paths, key=lambda option: (lane_cost(option), option))
        return {"from": origin, "to": destination, "lane_ids": list(chain), "free_flow_s": lane_cost(chain),
                "internal_distance_m": math.fsum(network.getLane(lane).getLength() for lane in chain)}

    for corridor in (event, references):
        for first, last in zip(corridor, corridor[1:]):
            movement(first, last)
    if set(event) & set(references):
        raise ValueError("reference corridor overlaps the event")
    phases = cfg["demand"]
    all_draws = [row for split in ("training", "pilot", "proposed_confirmatory", "sealed_contingency") for row in phases[split]]
    for key in ("id", "demand_seed", "behavior_seed"):
        if len({row[key] for row in all_draws}) != len(all_draws):
            raise ValueError(f"seed split overlaps by {key}")

    def total(ids, weight):
        return math.fsum(weight(network.getEdge(eid)) for eid in ids)

    def edge_seconds(edge):
        return edge.getLength() / edge.getSpeed()

    def edge_length(edge):
        return edge.getLength()

    events = []
    for edge_id in event:
        for lane in network.getEdge(edge_id).getLanes():
            if lane.allows("passenger"):
                events.append({"edge": edge_id, "lane": lane.getID(), "posted_mps": lane.getSpeed(),
                               "restricted_mps": lane.getSpeed() * rule["corridor_speed_multiplier"]})
    menus, movement_set, counts = [], {}, Counter()
    socs = [*cfg["vehicle"]["sensitivity_soc"], cfg["vehicle"]["primary_soc"]]
    for origin in design["origins"]:
        site_paths = {}
        records: list[dict] = []
        for route in origin["routes"]:
            edges = route["edges"]
            if len(edges) != len(set(edges)) or fingerprint(edges) != route["path_hash"]:
                raise ValueError("path hash or looplessness check failed")
            if edges[0] != origin["origin_edge"] or edges[-1] != cfg["vehicle"]["site_edges"][route["site_id"]]:
                raise ValueError("route endpoint changed")
            external = total(edges, edge_length)
            exposure = total(set(edges) & set(event), edge_length)
            if not math.isclose(external, route["external_distance_m"], abs_tol=1e-7) or not math.isclose(
                exposure, route["corridor_overlap_m"], abs_tol=1e-7
            ):
                raise ValueError("candidate geometry differs from the pinned network")
            turns = [movement(a, b) for a, b in zip(edges, edges[1:])]
            for turn in turns:
                movement_set[turn["from"], turn["to"]] = turn
            internal = math.fsum(turn["internal_distance_m"] for turn in turns)
            model = cfg["vehicle"]
            reserve, alpha, capacity = (model[k] for k in ("reserve_soc", "alpha_kwh_per_km", "usable_capacity_kwh"))
            modeled = reserve + alpha * external / (1000 * capacity)
            extended = reserve + alpha * (external + internal) / (1000 * capacity)
            if not math.isclose(modeled, route["modeled_critical_soc"], abs_tol=1e-10):
                raise ValueError("modeled energy threshold mismatch")
            record = {"site": route["site_id"], "kind": route["kind"], "path_hash": route["path_hash"],
                      "external_distance_m": external, "corridor_overlap_m": exposure,
                      "common_internal_allowance_s": math.fsum(turn["free_flow_s"] for turn in turns),
                      "included_internal_distance_m": internal,
                      "external_only_critical_soc": modeled, "primary_critical_soc": extended}
            site_paths.setdefault(route["site_id"], {})[route["kind"]] = edges
            records.append(record)
        if len(site_paths) != 3 or sum(len(paths) == 2 for paths in site_paths.values()) < 2:
            raise ValueError("origin lacks three sites or two distinct-site alternatives")
        for choices in site_paths.values():
            if len(choices) != 2:
                continue
            shortest, other = choices["free_flow"], choices["geometry_alternative"]
            base_length, alternative_length = total(shortest, edge_length), total(other, edge_length)
            shared_length = total(set(other) & set(shortest), edge_length)
            union_length = total(set(other) | set(shortest), edge_length)
            if (alternative_length / base_length > rule["base_alternative_length_ratio_max"]
                    or total(other, edge_seconds) / total(shortest, edge_seconds) >
                    rule["alternative_free_flow_time_ratio_max"]
                    or shared_length / union_length > rule["alternative_weighted_jaccard_max"]):
                raise ValueError("alternative violates the sealed thresholds")
        choices_by_soc = {}
        for soc in socs:
            eligible = [row for row in records if row["primary_critical_soc"] <= soc]
            external_only = [row for row in records if row["external_only_critical_soc"] <= soc]
            choice = {"routes": len(eligible), "sites": len({row["site"] for row in eligible}),
                      "external_only_routes": len(external_only),
                      "external_only_sites": len({row["site"] for row in external_only})}
            choices_by_soc[str(soc)] = choice
            counts[soc, "routes"] += len(eligible)
            counts[soc, "k2_eligible_origins"] += choice["sites"] >= 2
            counts[soc, "external_only_routes"] += choice["external_only_routes"]
            counts[soc, "external_only_k2_eligible_origins"] += choice["external_only_sites"] >= 2
        menus.append({"origin_edge": origin["origin_edge"], "exposure": origin["exposure"],
                      "feasible_by_soc": choices_by_soc, "candidates": records})

    routes_total = sum(len(origin["candidates"]) for origin in menus)
    if routes_total != design["candidate_route_count"] or routes_total * 4 * len(phases["proposed_confirmatory"]) > 1152:
        raise ValueError("sealed route count does not match its execution cap")
    return {
        "status": "VERIFIED_STATIC_GEOMETRY",
        "network_sha256": design["network_sha256"],
        "candidate_routes_verified": routes_total,
        "event_timing_s": [rule["event_start_s"], rule["event_end_s"]],
        "event_lanes": events, "menus": menus,
        "energy_geometry": {"primary": "external edges plus the common legal connector chains",
                            "sensitivity": "external edges only"},
        "aggregate_by_soc": {str(soc): {key: counts[soc, key] for key in (
            "routes", "k2_eligible_origins", "external_only_routes", "external_only_k2_eligible_origins",
        )} for soc in socs},
        "legal_connector_witnesses": [movement_set[key] for key in sorted(movement_set)],
        "note": "Static connector checks use SUMO's network reader. Microscopic validation of this new menu belongs to P3.",
    }


def main():
    root = project_root()
    result = verify_geometry(root)
    write_json(root / "results/stage5_1/p2/execution_geometry.json", result)
    print(f"{result['status']}: {result['candidate_routes_verified']} routes; {len(result['event_lanes'])} affected lanes")


if __name__ == "__main__":
    main()
