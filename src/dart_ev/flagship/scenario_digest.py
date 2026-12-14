"""Inexpensive scenario/content digests for snapshot identity (Phase 2).

When the reachable graph is a deterministic function of immutable topology,
forecast/field inputs, origins, budget and step, hashing those inputs is
semantically equivalent to hashing the expanded graph and far cheaper.
"""

from __future__ import annotations

import hashlib
import json


def topology_token(topology: dict) -> str:
    """Campaign-restricted topology fingerprint.

    Validity (Phase 2 confirmatory): topology geometry/turns/vehicle/config/fit
    are fixed campaign constants; only Field condition/event vary. Under those
    restrictions a compact token plus field payload is sufficient. Prefer
    ``topology_token_v2`` or ``semantic_graph_digest`` outside that regime.
    """
    roads = topology.get("roads") or {}
    stations = topology.get("stations") or []
    payload = {
        "n_roads": len(roads),
        "road_ids_head": sorted(roads)[:32],
        "stations": [
            (s.get("edge"), s.get("site"), s.get("arrival_pos_m"))
            for s in stations
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:32]


def topology_token_v2(topology: dict) -> str:
    """Stronger immutable topology identity (supplementary; not Phase-2 timing)."""
    roads = topology.get("roads") or {}
    turns = topology.get("turns") or {}
    stations = topology.get("stations") or []
    payload = {
        "road_ids": sorted(roads),
        "n_turns": len(turns),
        "stations": [
            (s.get("edge"), s.get("site"), s.get("arrival_pos_m"))
            for s in stations
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def field_to_payload(field) -> dict:
    event = getattr(field, "event", None)
    observed = getattr(field, "recent", None)
    # recent is a dict of aggregates; include size + sorted key sample for identity
    recent_meta = None
    if isinstance(observed, dict):
        keys = sorted(str(k) for k in observed.keys())
        recent_meta = {"n": len(keys), "head": keys[:16]}
    return {
        "condition": getattr(field, "condition", None),
        "issue": getattr(field, "issue", None),
        "event": event,
        "recent": recent_meta,
        "units": getattr(field, "units", None),
        "reserve_wh": (field.config or {}).get("reserve_wh") if getattr(field, "config", None) else None,
        "capacity_wh": (field.vehicle or {}).get("capacity_wh") if getattr(field, "vehicle", None) else None,
    }


def scenario_content_digest(
    *,
    topology: dict,
    field,
    origins: list,
    budget: int,
    step: int,
    k: int,
    traffic: str = "historical",
) -> str:
    blob = json.dumps(
        {
            "topology_token": topology_token(topology),
            "field": field_to_payload(field),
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
