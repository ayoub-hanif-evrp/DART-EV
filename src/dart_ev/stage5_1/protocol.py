"""Load only the authorized P0/P1 plan and verify its frozen inputs."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from dart_ev.paths import sumo_binary

from .evidence import file_hash, normalized_text_hash


def checked_protocol(root: Path, phase: str) -> tuple[dict, str]:
    records = root / "results" / "stage5_1"
    freeze = json.loads((records / "freeze.json").read_text(encoding="utf-8"))
    approvals = json.loads((records / "approvals.json").read_text(encoding="utf-8"))
    for name, expected in freeze["files"].items():
        if normalized_text_hash(root / name) != expected:
            raise ValueError(f"frozen document changed: {name}")
    config = yaml.safe_load((root / "configs" / "stage5_1.yaml").read_text(encoding="utf-8"))
    protocol = freeze["files"][config["research_protocol"]]
    if phase not in approvals["approved_phases"] or phase not in ("P0", "P1") or approvals["bound_protocol"] != protocol:
        raise ValueError(f"no researcher approval for {phase} under this protocol")
    if phase == "P1":
        integrity = json.loads((records / "p0_integrity.json").read_text(encoding="utf-8"))
        if integrity["status"] != "PASS_INTEGRITY" or integrity["protocol_sha256"] != protocol:
            raise ValueError("P0 integrity checkpoint is required before P1")
        provenance = json.loads((records / "provenance.json").read_text(encoding="utf-8"))
        for name, record in provenance["inputs"].items():
            if file_hash(root / name) != record["sha256"]:
                raise ValueError(f"baseline input changed: {name}")
        for tool, record in provenance["binaries"].items():
            path = sumo_binary(tool)
            if path is None or file_hash(path) != record["sha256"]:
                raise ValueError(f"SUMO executable provenance mismatch: {tool}")
    return config, protocol
