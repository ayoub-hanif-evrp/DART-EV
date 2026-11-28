"""Parse SUMO vehroute output with exit times into per-edge traversal durations."""
from __future__ import annotations

import logging
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

logger = logging.getLogger(__name__)


@dataclass
class EdgeTraversalObservation:
    vehicle_id: str
    edge_id: str
    entry_s: float
    exit_s: float
    duration_s: float
    teleported: bool = False
    partial: bool = False
    valid: bool = True

    def __post_init__(self) -> None:
        if self.partial or self.teleported:
            self.valid = False
        if not math.isfinite(self.duration_s) or self.duration_s <= 0:
            self.valid = False


@dataclass
class VehrouteParseSummary:
    n_vehicles: int = 0
    n_valid_traversals: int = 0
    n_excluded_teleport: int = 0
    n_excluded_unknown_teleport: int = 0
    n_excluded_partial: int = 0
    n_excluded_invalid: int = 0
    source_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_vehicles": self.n_vehicles,
            "n_valid_traversals": self.n_valid_traversals,
            "n_excluded_teleport": self.n_excluded_teleport,
            "n_excluded_unknown_teleport": self.n_excluded_unknown_teleport,
            "n_excluded_partial": self.n_excluded_partial,
            "n_excluded_invalid": self.n_excluded_invalid,
            "source_path": self.source_path,
        }


def _vehicle_teleported(vehicle: ET.Element) -> bool | None:
    explicit_zero = False
    for key in ("wasTeleported", "teleported"):
        val = vehicle.attrib.get(key, "").lower()
        if val in ("true", "1", "yes"):
            return True
        if val in ("false", "0", "no"):
            explicit_zero = True
    for route in vehicle.findall("route"):
        if route.attrib.get("state", "").lower() == "teleport":
            return True
    return False if explicit_zero else None


def _parse_floats(space_sep: str | None) -> list[float]:
    if not space_sep or not space_sep.strip():
        return []
    out: list[float] = []
    for tok in space_sep.split():
        try:
            value = float(tok)
            if not math.isfinite(value):
                return []
            out.append(value)
        except ValueError:
            return []
    return out


def _iter_route_segments(vehicle: ET.Element) -> Iterator[tuple[list[str], list[float], float]]:
    """Yield (edges, exit_times, depart) for each route child with exit times."""
    depart = float(vehicle.attrib.get("depart", vehicle.attrib.get("departLane", 0.0)))
    for route in vehicle.findall("route"):
        edges = route.attrib.get("edges", "").split()
        if not edges:
            continue
        exit_times = _parse_floats(route.attrib.get("exitTimes") or route.attrib.get("exit_times"))
        yield edges, exit_times, depart
        if exit_times:
            depart = exit_times[-1]


def parse_vehroute_traversals(
    vehroute_path: Path,
    *,
    exclude_teleports: bool = True,
    exclude_partials: bool = True,
) -> tuple[list[EdgeTraversalObservation], VehrouteParseSummary]:
    summary = VehrouteParseSummary(source_path=str(vehroute_path))
    observations: list[EdgeTraversalObservation] = []

    if not vehroute_path.is_file():
        return observations, summary

    context = ET.iterparse(vehroute_path, events=("end",))
    for _event, elem in context:
        if elem.tag != "vehicle":
            continue
        summary.n_vehicles += 1
        vid = elem.attrib.get("id", "")
        teleport = _vehicle_teleported(elem)

        for edges, exit_times, depart in _iter_route_segments(elem):
            if exclude_teleports and teleport is None:
                summary.n_excluded_unknown_teleport += len(edges)
                continue
            if exclude_teleports and teleport:
                summary.n_excluded_teleport += len(edges)
                continue
            partial = len(exit_times) < len(edges) or len(exit_times) == 0
            if exclude_partials and partial:
                summary.n_excluded_partial += len(edges)
                continue

            entry = float(depart)
            for i, eid in enumerate(edges):
                if i >= len(exit_times):
                    summary.n_excluded_partial += 1
                    continue
                exit_s = float(exit_times[i])
                dur = exit_s - entry
                if exclude_partials and (i == 0 or i == len(edges) - 1):
                    summary.n_excluded_partial += 1
                    entry = exit_s
                    continue
                obs = EdgeTraversalObservation(
                    vehicle_id=vid,
                    edge_id=eid,
                    entry_s=entry,
                    exit_s=exit_s,
                    duration_s=dur,
                    teleported=teleport is True,
                    partial=partial,
                )
                if not obs.valid:
                    summary.n_excluded_invalid += 1
                else:
                    summary.n_valid_traversals += 1
                    observations.append(obs)
                entry = exit_s
        elem.clear()

    return observations, summary


@dataclass
class BackgroundTraversalIndex:
    """Index of completed edge traversals for F4 queries."""

    by_edge: dict[str, list[EdgeTraversalObservation]] = field(default_factory=dict)
    summary: VehrouteParseSummary | None = None

    @classmethod
    def from_vehroute(cls, path: Path, **kwargs: Any) -> BackgroundTraversalIndex:
        obs, summary = parse_vehroute_traversals(path, **kwargs)
        by_edge: dict[str, list[EdgeTraversalObservation]] = {}
        for o in obs:
            by_edge.setdefault(o.edge_id, []).append(o)
        return cls(by_edge=by_edge, summary=summary)

    def completed_in_window(
        self,
        edge_id: str,
        *,
        t0: float,
        window_s: float,
    ) -> list[EdgeTraversalObservation]:
        """Traversals with exit_s <= t0 and exit_s >= t0 - window_s."""
        lo = t0 - window_s
        out: list[EdgeTraversalObservation] = []
        for o in self.by_edge.get(edge_id, []):
            if not o.valid:
                continue
            if o.exit_s <= t0 and o.exit_s >= lo:
                out.append(o)
        return out
