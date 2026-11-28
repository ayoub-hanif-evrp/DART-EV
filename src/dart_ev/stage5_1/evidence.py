"""Strict raw-record and provenance primitives shared by integration runs."""

from __future__ import annotations

import hashlib
import json
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from dart_ev.util.atomic_io import atomic_write_text


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalized_text_hash(path: Path) -> str:
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def write_json(path: Path, value) -> None:
    data = json.dumps(value, indent=2, sort_keys=True, allow_nan=False)
    atomic_write_text(path, data + "\n")


def number(value) -> float:
    if isinstance(value, bool):
        raise ValueError("boolean in numeric field")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"nonfinite numeric value: {value}")
    return result


def unique_xml(path: Path, root_name: str, tag: str) -> dict[str, ET.Element]:
    root = ET.parse(path).getroot()
    if root.tag != root_name:
        raise ValueError(f"{path.name}: expected {root_name} root, got {root.tag}")
    rows: dict[str, ET.Element] = {}
    for row in root.findall(tag):
        vehicle_id = row.attrib.get("id")
        if not vehicle_id or vehicle_id in rows:
            raise ValueError(f"{path.name}: missing or duplicate {tag} ID {vehicle_id!r}")
        rows[vehicle_id] = row
    return rows


def exact_trip(path: Path, vehicle_id: str) -> dict[str, str]:
    rows = unique_xml(path, "tripinfos", "tripinfo")
    if vehicle_id not in rows:
        raise ValueError(f"{path.name}: missing tripinfo for {vehicle_id}")
    return dict(rows[vehicle_id].attrib)


@dataclass(frozen=True)
class PhysicalRoute:
    edges: tuple[str, ...]
    depart_pos_m: float
    arrival_pos: float | str
    profile: str

    def __post_init__(self):
        if not self.edges or any(not edge or edge.startswith(":") or any(c.isspace() for c in edge) for edge in self.edges):
            raise ValueError("a physical route needs at least one external edge and canonical edge IDs")
        if not self.profile or number(self.depart_pos_m) < 0:
            raise ValueError("invalid probe profile or departure position")
        if self.arrival_pos != "end" and number(self.arrival_pos) < 0:
            raise ValueError("invalid arrival position")
        if len(self.edges) == 1 and self.arrival_pos != "end" and number(self.arrival_pos) < self.depart_pos_m:
            raise ValueError("same-edge route travels backwards")

    @property
    def path_hash(self) -> str:
        return fingerprint(list(self.edges))

    def distance_m(self, lengths_m: dict[str, float]) -> float:
        lengths = [number(lengths_m[edge]) for edge in self.edges]
        arrival = lengths[-1] if self.arrival_pos == "end" else number(self.arrival_pos)
        if any(length < 0 for length in lengths) or arrival > lengths[-1] or self.depart_pos_m > lengths[0]:
            raise ValueError("endpoint outside physical edge")
        distance = sum(lengths[:-1]) + arrival - self.depart_pos_m
        if distance < 0:
            raise ValueError("negative physical distance")
        return distance


def execution_identity(inputs: dict, route: PhysicalRoute | None) -> dict:
    identity = dict(inputs)
    identity["route"] = {
        "edges": list(route.edges),
        "path_hash": route.path_hash,
        "depart_pos_m": float(route.depart_pos_m),
        "arrival_pos": route.arrival_pos if route.arrival_pos == "end" else number(route.arrival_pos),
        "profile": route.profile,
    } if route is not None else None
    return identity


def register_execution(registry: dict, identity: dict) -> str:
    execution = fingerprint(identity)
    if registry.setdefault(execution, identity) != identity:
        raise ValueError("execution hash collision")
    return execution


def verified_manifest(directory: Path, identity: dict, required_outputs: tuple[str, ...]) -> dict:
    with (directory / "manifest.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream, parse_constant=number)
    if (
        manifest["identity"] != identity
        or manifest["execution_id"] != fingerprint(identity)
        or manifest["returncode"] != 0
        or type(manifest["effective_seed"]) is not int
        or manifest["effective_seed"] != identity["behavior_seed"]
        or manifest["error"] is not None
        or manifest["argv"].count("--seed") != 1
        or manifest["argv"][manifest["argv"].index("--seed") + 1] != str(identity["behavior_seed"])
        or manifest["sumo_version"] != identity["sumo_version"]
        or not manifest["started_utc"]
        or not manifest["ended_utc"]
        or manifest["configuration_sha256"] != identity["configuration_sha256"]
    ):
        raise ValueError(f"{directory.name}: execution manifest disagrees with inputs or execution failed")
    for name in required_outputs:
        if file_hash(directory / name) != manifest["outputs"][name]:
            raise ValueError(f"{directory.name}: altered output {name}")
    return manifest


EVENT_FIELDS = ("departed", "arrived", "teleport_start", "teleport_end")


def verified_events(rows: list[dict], start_s: int, horizon_s: int, step_s: int) -> dict[str, dict[str, list[int]]]:
    """Index exact IDs only after verifying continuity of the collector itself."""
    if horizon_s <= start_s or step_s <= 0 or (horizon_s - start_s) % step_s:
        raise ValueError("invalid event horizon")
    expected = range(start_s + step_s, horizon_s + 1, step_s)
    if len(rows) != len(expected):
        raise ValueError("missing or excess step event frames")
    events: dict[str, dict[str, list[int]]] = {key: {} for key in EVENT_FIELDS}
    for time, row in zip(expected, rows, strict=True):
        if type(row.get("t")) is not int or row["t"] != time:
            raise ValueError(f"event gap or duplicate at {time}")
        for key in EVENT_FIELDS:
            ids = row.get(key)
            if (not isinstance(ids, list) or not all(isinstance(vid, str) and vid for vid in ids)
                    or len(ids) != len(set(ids))):
                raise ValueError(f"invalid {key} ID list at {time}")
            for vid in ids:
                events[key].setdefault(vid, []).append(time)
                if key in ("departed", "arrived") and len(events[key][vid]) > 1:
                    raise ValueError(f"duplicate {key} ID {vid}")
    return events
