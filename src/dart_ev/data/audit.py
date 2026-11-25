"""Data audits for Stage 1 G1 evidence."""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

from dart_ev.data.charging import acquire_charging_inventory
from dart_ev.data.manifest import load_manifest
from dart_ev.data.traffic_workbook import parse_workbook
from dart_ev.data.vehicles import load_profiles
from dart_ev.paths import config_path, project_root, resolve_data_path, results_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file

logger = logging.getLogger(__name__)

SCENARIOS = ["normal", "rush_hour", "night", "friday_prayer", "ramadan_iftar"]


def _audit_sumo_network(cfg: dict[str, Any]) -> dict[str, Any]:
    net_xml = resolve_data_path(cfg["paths"]["sumo_network_xml"])
    net_gz = resolve_data_path(cfg["paths"]["sumo_network_gz"])
    path = net_xml if net_xml.is_file() else net_gz
    info: dict[str, Any] = {"path": str(path), "exists": path.is_file()}
    if not path.is_file():
        return {**info, "status": "missing"}

    if net_xml.is_file():
        info["sha256"] = sha256_file(net_xml)
        info["expected_sha256"] = cfg["paths"]["expected_net_sha256"]
        info["sha256_match"] = info["sha256"] == info["expected_sha256"]

    try:
        import sumolib  # noqa: PLC0415

        net = sumolib.net.readNet(str(path))
        edges = [e for e in net.getEdges() if not e.isSpecial()]
        info["edge_count"] = len(edges)
        info["junction_count"] = len(net.getNodes())
    except Exception as exc:  # noqa: BLE001
        info["sumolib_error"] = str(exc)

    scen_dir = resolve_data_path(cfg["paths"]["scenarios_dir"])
    configs = {}
    for name in SCENARIOS:
        p = scen_dir / f"{name}.sumocfg"
        configs[name] = {"path": str(p), "exists": p.is_file()}
        rou = scen_dir.parent / "routes" / f"{name}.rou.xml"
        configs[name]["route_file"] = str(rou)
        configs[name]["route_exists"] = rou.is_file()
        if rou.is_file():
            try:
                root = ET.parse(rou).getroot()
                flows = root.findall(".//flow")
                vehicles = root.findall(".//vehicle")
                routes = root.findall(".//route")
                configs[name]["counts"] = {
                    "flow": len(flows),
                    "vehicle": len(vehicles),
                    "route": len(routes),
                }
            except ET.ParseError as exc:
                configs[name]["parse_error"] = str(exc)
    info["scenarios"] = configs
    info["status"] = "ok" if path.is_file() else "missing"
    return info


def run_data_audit(force: bool = False) -> dict[str, Any]:
    out_json = project_root() / "reports" / "DATA_AUDIT.json"
    if out_json.is_file() and not force:
        import json

        return json.loads(out_json.read_text(encoding="utf-8"))

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    manifest_sumo = load_manifest("casablanca_sumo_v2_2")
    manifest_traffic = load_manifest("casablanca_traffic_workbook")
    manifest_charging = load_manifest("charging_inventory")

    charging = acquire_charging_inventory(force=False)
    traffic = parse_workbook()
    vehicles = load_profiles()

    audit: dict[str, Any] = {
        "sumo": _audit_sumo_network(cfg),
        "manifests": {
            "sumo": manifest_sumo,
            "traffic": manifest_traffic,
            "charging": manifest_charging,
        },
        "traffic_workbook": traffic,
        "charging_summary": charging,
        "vehicle_profiles": {
            "profiles": list(vehicles.get("profiles", {}).keys()),
        },
        "G1_checks": {
            "five_scenarios_present": all(
                _audit_sumo_network(cfg)["scenarios"][s]["exists"] for s in SCENARIOS
            ),
            "network_file_present": resolve_data_path(cfg["paths"]["sumo_network_xml"]).is_file()
            or resolve_data_path(cfg["paths"]["sumo_network_gz"]).is_file(),
        },
    }
    atomic_write_json(out_json, audit)
    results_dir().mkdir(parents=True, exist_ok=True)
    atomic_write_json(results_dir() / "data_audit_copy.json", audit)
    return audit