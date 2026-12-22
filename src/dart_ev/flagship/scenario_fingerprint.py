"""Complete immutable scenario identity for validation_v1 measurements.

Unlike the Phase 2 compact token, this fingerprint binds static topology,
turns, connectors/stations, calibration, vehicle and model configuration,
plus the variable forecast values, horizon, step, origins and k.
"""

from __future__ import annotations

import hashlib
import json


def _canon(value):
    if isinstance(value, dict):
        return {str(k): _canon(value[k]) for k in sorted(value, key=lambda x: str(x))}
    if isinstance(value, (list, tuple)):
        return [_canon(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def static_model_fingerprint(*, topology, fit, config, vehicle) -> str:
    roads = topology.get("roads") or {}
    turns = topology.get("turns") or {}
    stations = topology.get("stations") or []
    payload = {
        "roads": {str(k): _canon(roads[k]) for k in sorted(roads)},
        "turns": _canon(turns),
        "stations": _canon(stations),
        "connectors": _canon(topology.get("connectors") or topology.get("approaches") or []),
        "origins": _canon(topology.get("origins") or []),
        "corridors": _canon(topology.get("corridors") or {}),
        "bounds": _canon(topology.get("bounds")),
        "fit": _canon(fit),
        "config": _canon(config),
        "vehicle": _canon(vehicle),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def field_variable_payload(field) -> dict:
    recent = getattr(field, "recent", None) or {}
    recent_items = []
    if isinstance(recent, dict):
        for key in sorted(recent, key=lambda x: str(x)):
            recent_items.append([_canon(key), _canon(recent[key])])
    event = getattr(field, "event", None)
    return {
        "condition": getattr(field, "condition", None),
        "issue": getattr(field, "issue", None),
        "event": _canon(event) if event is not None else None,
        "recent": recent_items,
        "units": getattr(field, "units", None),
        "cutoff": getattr(field, "cutoff", None),
    }


def complete_scenario_digest(
    *,
    static_digest: str,
    field,
    origins,
    budget: int,
    step: int,
    k: int,
    traffic: str = "historical",
) -> str:
    blob = json.dumps(
        {
            "static": static_digest,
            "field": field_variable_payload(field),
            "origins": list(origins),
            "budget": int(budget),
            "step": int(step),
            "k": int(k),
            "traffic": traffic,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
