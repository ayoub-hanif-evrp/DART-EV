"""Representative EV profiles (frozen assumptions, sourced notes)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

from dart_ev.data.manifest import file_record, save_manifest
from dart_ev.paths import datasets_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

PROFILES: dict[str, dict[str, Any]] = {
    "dacia_spring_representative": {
        "label": "Dacia Spring representative (small battery)",
        "usable_capacity_kwh": 26.8,
        "gross_capacity_kwh": 27.4,
        "mass_kg": 1015,
        "connectors": ["type2_ac", "ccs_dc_optional"],
        "source_url": "https://www.dacia.ma/gamme-electrique-et-hybride/spring-city-car/compare-specifications.html",
        "source_date": "2026-11-25",
        "notes": "Verify trim; CCS may be optional. Simulation assumptions separated from verified fields.",
        "sumo_vehicle_type": "electric_passenger_small",
    },
    "megane_etech_representative": {
        "label": "Renault Megane E-Tech representative",
        "usable_capacity_kwh": 60.0,
        "gross_capacity_kwh": 60.0,
        "mass_kg": 1755,
        "connectors": ["type2_ac", "ccs_dc"],
        "source_url": "https://www.renault.ma/e-tech-electric/recharge.html",
        "source_date": "2026-11-25",
        "notes": "Usable vs gross not independently re-verified on this date; marked as representative.",
        "sumo_vehicle_type": "electric_passenger_medium",
    },
}


def vehicle_specs_dir() -> Path:
    return datasets_dir() / "vehicle_specs"


def ensure_vehicle_spec_files(force: bool = False) -> dict[str, Any]:
    d = vehicle_specs_dir()
    d.mkdir(parents=True, exist_ok=True)
    yaml_path = d / "profiles.yaml"
    csv_path = d / "profiles.csv"

    if yaml_path.is_file() and not force:
        return {"status": "ok", "path": str(yaml_path)}

    body = {
        "version": 1,
        "frozen_utc": "2026-11-25T00:00:00Z",
        "profiles": PROFILES,
        "energy_surrogate_defaults": {
            "dacia_spring_representative": {"alpha_kwh_per_km": 0.14, "p_aux_kw": 0.8},
            "megane_etech_representative": {"alpha_kwh_per_km": 0.17, "p_aux_kw": 1.0},
        },
    }
    atomic_write_json(yaml_path.with_suffix(".yaml.json"), body)  # machine backup
    with yaml_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(body, f, sort_keys=False)

    import pandas as pd

    rows = []
    for pid, prof in PROFILES.items():
        rows.append({"profile_id": pid, **prof})
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    save_manifest(
        "vehicle_profiles",
        url=None,
        license_info="research assumptions + manufacturer public pages",
        files=[file_record(yaml_path, role="derived"), file_record(csv_path, role="derived")],
    )
    return {"status": "ok", "path": str(yaml_path), "profiles": list(PROFILES)}


def load_profiles() -> dict[str, Any]:
    yaml_path = vehicle_specs_dir() / "profiles.yaml"
    ensure_vehicle_spec_files()
    with yaml_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)