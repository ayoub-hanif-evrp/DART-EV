"""Parse SUMO battery and tripinfo energy fields (Wh -> kWh)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


def _wh_to_kwh(raw: str | float | None) -> float | None:
    """SUMO battery-export capacities/consumptions are in Wh when capacity is set in Wh."""
    if raw is None:
        return None
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    if not (v == v):  # NaN
        return None
    return v / 1000.0


def probe_energy_from_tripinfo(trip: dict[str, str]) -> float | None:
    for key in (
        "energyConsumption",
        "energyUsed",
        "batteryConsumption",
        "totalEnergyConsumed",
    ):
        if key in trip:
            return _wh_to_kwh(trip[key])
    return None


def parse_tripinfo_rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    root = ET.parse(path).getroot()
    rows: list[dict[str, Any]] = []
    seen = set()
    for trip in root.findall("tripinfo"):
        attrs = dict(trip.attrib)
        vehicle_id = attrs.get("id")
        if not vehicle_id or vehicle_id in seen:
            raise ValueError(f"{path.name}: missing or duplicate tripinfo ID {vehicle_id!r}")
        seen.add(vehicle_id)
        row: dict[str, Any] = {
            "id": vehicle_id,
            "duration": float(attrs.get("duration", "nan")),
            "routeLength": float(attrs.get("routeLength", "nan")),
            "timeLoss": float(attrs.get("timeLoss", "0")),
            "waitingTime": float(attrs.get("waitingTime", "0")),
            "arrival": float(attrs.get("arrival", "nan")),
            "depart": float(attrs.get("depart", "nan")),
            "devices": attrs.get("devices"),
        }
        for k in ("teleported", "teleport", "rerouteNo", "vaporized"):
            if k in attrs:
                row[k] = attrs[k]
        e = probe_energy_from_tripinfo(attrs)
        if e is not None:
            row["probe_energy_kwh"] = e
        rows.append(row)
    return rows


def parse_battery_totals(path: Path) -> dict[str, float]:
    """
    Per-vehicle net energy use (kWh) from battery-export.

    Prefer chronological charge drop (initial - final actualBatteryCapacity).
    Also record gross totalEnergyConsumed for diagnostics.
    """
    if not path.is_file():
        return {}
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return {}

    first_charge: dict[str, float] = {}
    last_charge: dict[str, float] = {}
    last_total_consumed: dict[str, float] = {}
    last_total_regen: dict[str, float] = {}

    for step in root.findall("timestep"):
        for veh in step.findall("vehicle"):
            vid = veh.attrib.get("id")
            if not vid:
                continue
            cap = veh.attrib.get("actualBatteryCapacity")
            if cap is not None:
                c = float(cap)
                if vid not in first_charge:
                    first_charge[vid] = c
                last_charge[vid] = c
            if "totalEnergyConsumed" in veh.attrib:
                last_total_consumed[vid] = float(veh.attrib["totalEnergyConsumed"])
            if "totalEnergyRegenerated" in veh.attrib:
                last_total_regen[vid] = float(veh.attrib["totalEnergyRegenerated"])

    totals: dict[str, float] = {}
    for vid in set(first_charge) | set(last_total_consumed):
        if vid in first_charge and vid in last_charge:
            drop_wh = max(0.0, first_charge[vid] - last_charge[vid])
            totals[vid] = drop_wh / 1000.0
        elif vid in last_total_consumed:
            gross = last_total_consumed.get(vid, 0.0)
            regen = last_total_regen.get(vid, 0.0)
            totals[vid] = max(0.0, gross - regen) / 1000.0
    return totals
