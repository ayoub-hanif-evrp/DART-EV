"""SUMO electric probe trips for independent energy validation."""
from __future__ import annotations

import json
import logging
import random
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from dart_ev.data.vehicles import load_profiles
from dart_ev.energy.battery_parse import parse_battery_totals, parse_tripinfo_rows
from dart_ev.network.graph import get_cached_graph, load_net_path
from dart_ev.paths import config_path, results_dir, sumo_binary
from dart_ev.traffic.simulate import _build_derived_sumocfg, _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)


def energy_results_dir() -> Path:
    d = results_dir() / "energy"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _shortest_path_edges(g, origin: str, dest: str) -> list[str] | None:
    import networkx as nx

    try:
        return nx.shortest_path(g.nx_digraph, origin, dest)
    except nx.NetworkXNoPath:
        return None


def _vtype_xml(profile_id: str, specs: dict[str, Any]) -> str:
    usable_wh = float(specs.get("usable_capacity_kwh", 26.8)) * 1000.0
    mass = float(specs.get("mass_kg", 1100))
    # SUMO 1.28 expects battery capacity via <param>, not device.* attributes on vType.
    return (
        f'<vType id="ev_{profile_id}" vClass="passenger" emissionClass="Energy/unknown" '
        f'mass="{mass}" length="4.2" maxSpeed="30">\n'
        f'  <param key="has.battery.device" value="true"/>\n'
        f'  <param key="maximumBatteryCapacity" value="{usable_wh:.0f}"/>\n'
        f'  <param key="actualBatteryCapacity" value="{usable_wh:.0f}"/>\n'
        f"</vType>"
    )


def _build_probe_plan(
    seed: int,
    *,
    min_combos: int,
    scenarios: list[str],
    departures: list[int],
    profiles: list[str],
) -> list[dict[str, Any]]:
    graph = get_cached_graph()
    nodes = list(graph.nx_digraph.nodes())
    rng = random.Random(seed)

    od_pairs: list[tuple[str, str]] = []
    attempts = 0
    while len(od_pairs) < max(12, min_combos // max(1, len(scenarios))) and attempts < 5000:
        attempts += 1
        o, d = rng.sample(nodes, 2)
        p = _shortest_path_edges(graph, o, d)
        if p:
            od_pairs.append((o, d))

    plan: list[dict[str, Any]] = []
    idx = 0
    while len(plan) < min_combos:
        scenario = scenarios[idx % len(scenarios)]
        dep = departures[idx % len(departures)]
        profile = profiles[idx % len(profiles)]
        o, d = od_pairs[idx % len(od_pairs)]
        path = _shortest_path_edges(graph, o, d) or []
        if not path:
            idx += 1
            continue
        plan.append(
            {
                "probe_id": f"p{idx}_{scenario}_{dep}_{profile}",
                "scenario": scenario,
                "departure_s": int(dep),
                "profile": profile,
                "origin_edge": o,
                "dest_edge": d,
                "edges": path,
            }
        )
        idx += 1

    while len(plan) < min_combos and od_pairs:
        o, d = rng.choice(od_pairs)
        path = _shortest_path_edges(graph, o, d) or []
        if not path:
            continue
        plan.append(
            {
                "probe_id": f"p_extra_{len(plan)}",
                "scenario": scenarios[len(plan) % len(scenarios)],
                "departure_s": int(departures[len(plan) % len(departures)]),
                "profile": profiles[0],
                "origin_edge": o,
                "dest_edge": d,
                "edges": path,
            }
        )
    return plan


def _write_probe_routes(path: Path, plan: list[dict[str, Any]], profiles_doc: dict) -> None:
    lines = ['<?xml version="1.0"?>', "<routes>", "<!-- probe-only fleet -->"]
    vtypes = {p["profile"] for p in plan}
    for pid in vtypes:
        lines.append(_vtype_xml(pid, profiles_doc["profiles"][pid]))
    for i, trip in enumerate(plan):
        edges = " ".join(trip["edges"])
        pid = trip["profile"]
        dep = int(trip["departure_s"])
        vid = trip.get("probe_id", f"probe{i}")
        lines.append(
            f'  <vehicle id="{vid}" type="ev_{pid}" depart="{dep}" departPos="0" departSpeed="max">'
            f'<route edges="{edges}"/></vehicle>'
        )
    lines.append("</routes>")
    path.write_text("\n".join(lines), encoding="utf-8")


def _run_scenario_with_probes(
    scenario: str,
    probe_routes: Path,
    out_dir: Path,
    scenario_routes: Path,
    net_path: Path,
    begin: int,
    end: int,
    *,
    seed: int,
) -> subprocess.CompletedProcess[str]:
    if type(seed) is not int:
        raise ValueError("SUMO behavioral seed must be an explicit integer")
    sumo = sumo_binary("sumo")
    assert sumo is not None
    cfg = out_dir / f"probe_{scenario}.sumocfg"
    tripinfo = out_dir / f"probe_{scenario}_tripinfo.xml"
    battery = out_dir / f"probe_{scenario}_battery.xml"

    root = ET.Element("configuration")
    inp = ET.SubElement(root, "input")
    ET.SubElement(inp, "net-file", {"value": str(net_path)})
    # SUMO accepts comma-separated route files (space breaks Windows absolute paths).
    rf = f"{scenario_routes},{probe_routes}"
    ET.SubElement(inp, "route-files", {"value": rf})
    tm = ET.SubElement(root, "time")
    ET.SubElement(tm, "begin", {"value": str(begin)})
    ET.SubElement(tm, "end", {"value": str(end)})
    ET.SubElement(tm, "step-length", {"value": "1"})
    out = ET.SubElement(root, "output")
    ET.SubElement(out, "tripinfo-output", {"value": str(tripinfo)})
    ET.SubElement(out, "battery-output", {"value": str(battery)})
    proc = ET.SubElement(root, "processing")
    ET.SubElement(proc, "time-to-teleport", {"value": "300"})
    ET.ElementTree(root).write(cfg, encoding="UTF-8", xml_declaration=True)

    return subprocess.run(
        [str(sumo), "-c", str(cfg), "--seed", str(seed)],
        cwd=str(out_dir),
        capture_output=True,
        text=True,
        timeout=7200,
        check=False,
    )


def run_energy_probes(force: bool = False) -> dict[str, Any]:
    out_dir = energy_results_dir()
    summary_path = out_dir / "probe_summary.json"
    if summary_path.is_file() and not force:
        return json.loads(summary_path.read_text(encoding="utf-8"))

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    seed = int(cfg.get("seed", 20261125))
    profiles_doc = load_profiles()
    scenarios = cfg.get("scenarios", {}).get("development", ["normal", "rush_hour", "night"])
    departures = cfg.get("departures_seconds", [900, 1500, 2100])
    profile_ids = [
        cfg.get("vehicles", {}).get("primary_profile", "dacia_spring_representative"),
        cfg.get("vehicles", {}).get("secondary_profile", "megane_etech_representative"),
    ]
    min_combos = int(cfg.get("energy", {}).get("probe_min_combinations", 24))

    plan = _build_probe_plan(
        seed,
        min_combos=min_combos,
        scenarios=scenarios,
        departures=departures,
        profiles=profile_ids,
    )
    plan_path = out_dir / "probe_plan.json"
    atomic_write_json(plan_path, {"seed": seed, "plan": plan})

    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO not available"}

    net_path = load_net_path()
    scen_dir = _scenario_dir()
    graph = get_cached_graph()

    all_rows: list[dict[str, Any]] = []
    runs: dict[str, Any] = {}

    # Group probes by scenario for background demand context
    by_scenario: dict[str, list[dict[str, Any]]] = {s: [] for s in scenarios}
    for p in plan:
        by_scenario.setdefault(p["scenario"], []).append(p)

    for scenario, trips in by_scenario.items():
        if not trips:
            continue
        scen_out = out_dir / scenario
        scen_out.mkdir(parents=True, exist_ok=True)
        probe_rou = scen_out / "probes.rou.xml"
        _write_probe_routes(probe_rou, trips, profiles_doc)
        rou_src = scen_dir.parent / "routes" / f"{scenario}.rou.xml"

        proc = _run_scenario_with_probes(
            scenario,
            probe_rou,
            scen_out,
            rou_src,
            net_path,
            begin=0,
            end=3600,
            seed=seed,
        )

        tripinfo = scen_out / f"probe_{scenario}_tripinfo.xml"
        battery = scen_out / f"probe_{scenario}_battery.xml"
        trip_rows = parse_tripinfo_rows(tripinfo)
        batt = parse_battery_totals(battery)

        by_id = {r["id"]: r for r in trip_rows}
        for trip in trips:
            vid = trip["probe_id"]
            tr = by_id.get(vid, {})
            km = float(tr.get("routeLength", float("nan"))) / 1000.0
            hours = float(tr.get("duration", float("nan"))) / 3600.0
            measured = tr.get("probe_energy_kwh")
            if measured is None:
                measured = batt.get(vid)
            all_rows.append(
                {
                    "probe_id": vid,
                    "scenario": scenario,
                    "departure_s": trip["departure_s"],
                    "profile": trip["profile"],
                    "origin_edge": trip["origin_edge"],
                    "dest_edge": trip["dest_edge"],
                    "route_edges": " ".join(trip["edges"]),
                    "distance_km": km,
                    "duration_s": tr.get("duration"),
                    "duration_hours": hours,
                    "probe_energy_kwh": measured,
                    "teleported": tr.get("teleported"),
                    "returncode": proc.returncode,
                }
            )

        runs[scenario] = {
            "returncode": proc.returncode,
            "stdout_tail": (proc.stdout or "")[-2000:],
            "stderr_tail": (proc.stderr or "")[-2000:],
            "tripinfo": str(tripinfo),
            "battery": str(battery),
            "n_probes": len(trips),
            "probe_routes": str(probe_rou),
            "background_routes": str(rou_src),
        }

    df = pd.DataFrame(all_rows)
    df.to_csv(out_dir / "probe_results.csv", index=False)
    result = {
        "status": "ok" if all(r.get("returncode") == 0 for r in runs.values()) else "partial",
        "n_probes": len(all_rows),
        "scenarios": runs,
        "plan_path": str(plan_path),
        "results_csv": str(out_dir / "probe_results.csv"),
        "graph_net": str(graph.net_path),
    }
    atomic_write_json(summary_path, result)
    return result
