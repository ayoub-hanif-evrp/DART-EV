"""Freeze pilot config and hash before computing outcomes."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import config_path, project_root, reports_dir, results_dir as stage_results_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file, stable_json_hash


def load_frozen_config() -> dict[str, Any]:
    with config_path().open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def freeze_protocol(force: bool = False) -> dict[str, Any]:
    reports_dir().mkdir(parents=True, exist_ok=True)
    proto_path = reports_dir() / "PILOT_PROTOCOL.md"
    stage_results_dir().mkdir(parents=True, exist_ok=True)
    freeze_path = stage_results_dir() / "pilot_freeze.json"

    if freeze_path.is_file() and not force:
        return json.loads(freeze_path.read_text(encoding="utf-8"))

    cfg = load_frozen_config()
    cfg_hash = stable_json_hash(cfg)
    config_sha = sha256_file(config_path())

    md = f"""# PILOT_PROTOCOL (frozen)

Frozen UTC: {datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

Config path: `configs/stage1.yaml`  
Config SHA256: `{config_sha}`  
Stable content hash: `{cfg_hash}`

## Predeclared design

- Seed: {cfg.get("seed")}
- Departures (s): {cfg.get("departures_seconds")}
- Development scenarios: {cfg.get("scenarios", {}).get("development")}
- Holdout scenarios: {cfg.get("scenarios", {}).get("holdout")}
- Safety margin b: {cfg.get("safety_margin", {}).get("primary_b_fraction")}
- SOC grid (%): {cfg.get("soc_grid_percent")}
- k values: {cfg.get("redundancy_k")}
- Candidate cap: {cfg.get("routing", {}).get("candidate_cap")}
- Policies: {cfg.get("pilot_policies")}

Amendments must be recorded with rationale and timestamp **before** inspecting affected outcomes.
"""
    proto_path.write_text(md, encoding="utf-8")

    payload = {
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "config_path": str(config_path()),
        "config_sha256": config_sha,
        "config_hash": cfg_hash,
        "config": cfg,
    }
    atomic_write_json(freeze_path, payload)
    return payload