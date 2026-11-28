#!/usr/bin/env python3
"""Separate reconstruction of P3-R1 forecasts, physical outcomes and accounting."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from stage5_1_verify_raw import aggregates, clocks, digest, independent_traversals, probe_record, read, require, xml_ids


def frozen_window(directory, demand, cutoff, width):
    windows = aggregates(directory, cutoff - width, cutoff)
    require(set(windows) == {(left, left + 60) for left in range(cutoff - width, cutoff, 60)},
            "independent prediction boundary contains incomplete or repeated bins")
    states = read(directory / "samples.json")
    require(states["start_s"] == 0 and states["end_s"] == cutoff and not states["probe_trace"],
            "independent field received an input beyond the cutoff")
    _, events = clocks(directory, 0, cutoff, 1)
    require(all("stage5_1_probe" not in items for items in events.values()), "causal field contains a probe")
    agg, passage = defaultdict(list), defaultdict(list)
    for rows in windows.values():
        for edge, row in rows.items():
            weight = Decimal(row["sampledSeconds"])
            if weight == 0 and "speed" not in row:
                continue
            speed = Decimal(row["speed"])
            require(weight >= 0 and speed >= 0, "invalid raw aggregate support")
            agg[edge].append((weight, speed))
    source = {vid: entry.find("route").get("edges").split() for vid, entry in xml_ids(demand, "vehicle").items()}
    observed = {vid: [edge for edge in row.find("route").get("edges").split() if not edge.startswith(":")]
                for vid, row in xml_ids(directory / "vehroute.xml", "vehicle").items() if row.find("route") is not None}
    for row in independent_traversals(directory, events, cutoff, width):
        if observed.get(row["vehicle_id"]) == source.get(row["vehicle_id"]) and row["vehicle_id"] in source:
            passage[row["edge_id"]].append(Decimal(str(row["duration_s"])))
    return (agg, passage)


def verify_predictions(plan, forecast, raw, training):
    cutoff, width = forecast["cutoff_s"], forecast["width_s"]
    require((cutoff, width) == (1440, 300), "independent forecast cutoff differs from authorization")
    history = [frozen_window(training / row["run"], training / "inputs" / f"{row['run'].split('_')[0]}.rou.xml",
                             cutoff, width) for row in plan["training"]]
    current = {(row["draw"], row["arm"]): frozen_window(raw / "runs" / row["run"], raw / row["demand"], cutoff, width)
               for row in plan["planned_runs"] if row["horizon_s"] == cutoff}
    routes = {row["key"]: row for row in plan["routes"]}
    seen, discrepancy = set(), 0.0
    for row in forecast["predictions"]:
        expected_key = f"{row['draw']}_{row['arm']}_{row['route']}"
        require(row["key"] == expected_key and expected_key not in seen, "duplicate prediction or route join")
        seen.add(expected_key)
        route = routes[row["route"]]
        require(route["path_hash"] == row["path_hash"] and route["site_id"] == row["site_id"], "wrong exact prediction route")
        fresh = [current[row["draw"], row["arm"]]]
        for method, predicted in row["prediction_s"].items():
            times = []
            missing, floors = 0, 0
            source_hist = defaultdict(int)
            for edge in route["edges"]:
                geo = plan["edge_geometry"][edge]
                length = Decimal(str(geo["length_m"]))
                free = length / Decimal(str(geo["speed_mps"]))
                sources = []
                if method.endswith("A"):
                    for table, _ in history if method.startswith("H") else fresh:
                        all_obs = table.get(edge, ())
                        weight = sum(item[0] for item in all_obs)
                        if weight >= 30:
                            sources.append((weight, sum(w * speed for w, speed in all_obs)))
                    if sources:
                        speed = sum(second for _, second in sources) / sum(first for first, _ in sources)
                        floors += speed < Decimal("0.5")
                        times.append(length / max(speed, Decimal("0.5")))
                elif method.endswith("T"):
                    for _, table in history if method.startswith("H") else fresh:
                        obs = table.get(edge, ())
                        if len(obs) >= 3:
                            sources.append((len(obs), sum(obs)))
                    if sources:
                        times.append(sum(second for _, second in sources) / sum(first for first, _ in sources))
                if not sources:
                    missing += 1
                    times.append(free)
                source_hist[str(len(sources))] += 1
            reconstructed = float(sum(times) + Decimal(str(route["common_internal_allowance_s"])))
            discrepancy = max(discrepancy, abs(reconstructed - predicted))
            info = row["support"][method]
            require(abs(reconstructed - predicted) <= 1e-8 and missing == info["fallback_edges"]
                    and floors == info["speed_floor_edges"]
                    and dict(source_hist) == {str(key): value for key, value in info["source_draw_count_histogram"].items()},
                    f"independent cost or fallback mismatch for {expected_key} {method}")
    require(seen == {row["run"] for row in plan["planned_core"]}, "prediction verifier did not cover the complete plan")
    return {"routes_verified": len(seen), "methods_per_route": 5, "maximum_absolute_difference_s": discrepancy,
            "trained_sources": len(history), "current_sources": len(current), "cutoff_s": cutoff,
            "complete_bin_width_s": 60, "status": "VERIFIED_CAUSAL_PREDICTIONS"}


def verify_outcomes(plan, raw, compact):
    t0, horizon = 1500, 3300
    rows = {row["key"]: row for row in compact["entries"]}
    routes = {row["key"]: row for row in plan["routes"]}
    net = plan["network_repository_path"]
    counts = defaultdict(int)
    for item in plan["planned_core"]:
        key = item["run"]
        row = rows[key]
        if row["outcome"] is None:
            counts["missing"] += 1
            continue
        directory = raw / "runs" / key
        manifest = read(directory / "manifest.json")
        require(manifest["execution_id"] == row["execution_id"] and manifest["effective_seed"] == item["behavior_seed"],
                "standalone output identity changed")
        for file, expected in manifest["outputs"].items():
            require(digest(directory / file) == expected, "standalone raw evidence hash differs")
        with (directory / "tripinfo.xml").open(encoding="utf-8") as stream:
            header = stream.read(8192).split("-->", 1)[0]
        require(f'<seed value="{item["behavior_seed"]}"/>' in header and "sumo 1.28.0" in header,
                "raw simulator header has a different seed or build")
        expected = routes[item["route"]]
        leg = {"edges": expected["edges"], "profile": plan["vehicle"]["profile"], "depart_pos_m": 0, "arrival_pos": "end"}
        spec = {"probe": leg, "horizon_s": horizon, "decision_s": t0, "net": str(Path(net).resolve())}
        _, events = clocks(directory, 0, horizon, 1)
        try:
            result = probe_record(directory, spec, read(directory / "samples.json"), events,
                                  {"clock_tolerance_s": 1, "endpoint_tolerance_m": 0.001})
        except (KeyError, ValueError, RuntimeError) as error:
            require(row["outcome_status"] == "invalid", f"standalone physical check failed for {key}: {error}")
            result = {"status": "invalid"}
        require(result["status"] == row["outcome_status"], f"standalone physical status differs for {key}")
        if result["status"] == "valid":
            for field in ("depart_s", "arrival_s", "duration_s", "insertion_delay_s", "request_to_arrival_s"):
                require(math.isclose(result[field], row["outcome"][field], abs_tol=1e-10), f"standalone {field} differs")
        counts[result["status"]] += 1
    return {"statuses": dict(counts), "planned": len(rows), "status": "VERIFIED_PHYSICAL_OUTPUTS"}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("results/stage5_1/raw/p3-r1-v1"))
    parser.add_argument("--compact", type=Path, default=Path("results/stage5_1/p3_r1"))
    args = parser.parse_args()
    plan = read(args.raw / "plan.json")
    results = verify_outcomes(plan, args.raw, read(args.compact / "execution_outcomes.json"))
    print(json.dumps(results, indent=2))
