"""Strict Wh accounting of the unique SUMO battery probe."""

from __future__ import annotations

import gzip
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from dart_ev.incremental.sumo_support import PROBE, require


def xml(path):
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as stream:
            return ET.parse(stream).getroot()
    return ET.parse(path).getroot()


def number(row, key):
    value = float(row[key])
    require(math.isfinite(value), f"nonfinite {key}")
    return value


@dataclass(frozen=True)
class Tick:
    time: float
    lane: str
    pos: float
    speed: float
    accel: float
    signed_wh: float
    gross_wh: float
    regen_wh: float
    capacity_wh: float
    maximum_wh: float


def read_trace(path, probe=PROBE):
    root = xml(path)
    require(root.tag == "battery-export", "invalid battery root")
    ticks = []
    prior_clock = -math.inf
    for step in root.findall("timestep"):
        time = number(step.attrib, "time")
        require(time > prior_clock, "duplicate or unsorted battery timestep")
        prior_clock = time
        vehicles = step.findall("vehicle")
        require(len(vehicles) <= 1, "duplicate or unexpected battery vehicles")
        if not vehicles:
            continue
        row = vehicles[0].attrib
        require(row["id"] == probe, "wrong battery probe ID")
        require(row["chargingStationId"] in {"NULL", "", "none"} and number(row, "energyCharged") == 0,
                "charging on access path")
        require(bool(row["lane"]), "battery record lacks a physical lane")
        ticks.append(Tick(time, row["lane"], number(row, "posOnLane"), number(row, "speed"),
                          number(row, "acceleration"), number(row, "energyConsumed"),
                          number(row, "totalEnergyConsumed"), number(row, "totalEnergyRegenerated"),
                          number(row, "actualBatteryCapacity"), number(row, "maximumBatteryCapacity")))
    require(bool(ticks), "missing probe battery trace")
    require(all(b.time - a.time == 1 for a, b in pairwise(ticks)), "missing battery step")
    return ticks


def account(ticks, initial_wh, maximum, precision):
    require(ticks and 0 <= initial_wh <= maximum, "invalid initial battery state")
    peak = 0.0
    last_gross = last_regen = 0.0
    energy = initial_wh
    max_balance = 0.0
    clipped = 0
    for tick in ticks:
        require(abs(tick.maximum_wh - maximum) <= precision, "wrong maximum battery capacity")
        gross = tick.gross_wh - last_gross
        regen = tick.regen_wh - last_regen
        require(gross >= -precision and regen >= -precision, "decreasing battery counter")
        signed = gross - regen
        require(abs(signed - tick.signed_wh) <= precision, "signed energy disagrees with counters")
        raw = energy - signed
        clipped += not (-precision <= raw <= maximum + precision)
        energy = min(maximum, max(0, raw))
        max_balance = max(max_balance, abs(energy - tick.capacity_wh))
        require(abs(energy - tick.capacity_wh) <= precision, "capacity fails bounded recurrence")
        peak = max(peak, tick.gross_wh - tick.regen_wh)
        last_gross, last_regen = tick.gross_wh, tick.regen_wh
    return {"peak_wh": peak, "gross_wh": last_gross, "regenerated_wh": last_regen,
            "net_wh": last_gross-last_regen, "max_tick_balance_wh": max_balance, "clipped_steps": clipped}


def exact_trip(path, probe=PROBE):
    root = xml(path)
    require(root.tag == "tripinfos", "invalid tripinfo root")
    matches = [row for row in root.findall("tripinfo") if row.get("id") == probe]
    require(len(matches) == 1, "tripinfo probe identity is missing or ambiguous")
    return matches[0]


def reconcile(ticks, trip, initial_wh, capacity_wh, limits, *, require_unsaturated):
    summary = account(ticks, initial_wh, capacity_wh, limits["xml_absolute_tolerance_wh"])
    battery = trip.find("battery")
    require(battery is not None, "nested tripinfo battery missing")
    terminal = battery.attrib
    gross = number(terminal, "totalEnergyConsumed")
    regen = number(terminal, "totalEnergyRegenerated")
    terminal_capacity = number(terminal, "actualBatteryCapacity")
    gross_step, regen_step = gross-ticks[-1].gross_wh, regen-ticks[-1].regen_wh
    tolerance = max(limits["tripinfo_absolute_tolerance_wh"],
                    limits["tripinfo_relative_tolerance"] * summary["gross_wh"])
    terminal_clock = number(trip.attrib, "arrival")
    gap = terminal_clock-ticks[-1].time
    require(gap in (0, 1), "battery and tripinfo terminal clocks disagree")
    precision = limits["xml_absolute_tolerance_wh"]
    require(gross_step >= -precision and regen_step >= -precision, "terminal counters decrease")
    if gap == 0:
        require(max(gross_step, regen_step) <= precision, "counters disagree at same step")
    raw_terminal_capacity = ticks[-1].capacity_wh - gross_step + regen_step
    reconciled_capacity = min(capacity_wh, max(0, raw_terminal_capacity))
    balance = abs(terminal_capacity-reconciled_capacity)
    require(balance <= tolerance, "terminal counter/capacity balance differs")
    summary["clipped_steps"] += not (-precision <= raw_terminal_capacity <= capacity_wh+precision)
    require(not require_unsaturated or (summary["clipped_steps"] == 0 and number(terminal, "depleted") == 0),
            "reference battery clipped or depleted")
    summary["tripinfo_delta_wh"] = {"gross_terminal_increment": gross_step, "regen_terminal_increment": regen_step,
                                    "unexplained_capacity": balance}
    summary["terminal_sample_gap_s"] = gap
    summary["terminal_capacity_wh"] = terminal_capacity
    summary["tripinfo_depleted"] = int(number(terminal, "depleted"))
    summary["gross_wh"], summary["regenerated_wh"], summary["net_wh"] = gross, regen, gross-regen
    summary["peak_wh"] = max(summary["peak_wh"], gross-regen)
    return summary


def first_crossing(ticks, budget_wh):
    for tick in ticks:
        if tick.gross_wh-tick.regen_wh > budget_wh:
            return tick.time
    return None
