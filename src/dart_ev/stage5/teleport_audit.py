"""Teleport detection for probe validity (never infer zero from missing attrs)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TeleportAudit:
    source: str
    teleport_count: int | None  # None = unknown, not zero
    teleport_event_ids: list[str] = field(default_factory=list)
    reroute_count: int | None = None
    valid: bool = False
    invalid_reason: str = ""
    notes: list[str] = field(default_factory=list)


_TRUTHY = frozenset({"1", "true", "yes", "True", "TRUE"})


def _tripinfo_teleport_known(attrs: dict[str, str]) -> tuple[int | None, list[str]]:
    """Return count if known; None if attribute absent (not zero)."""
    for key in ("teleported", "teleport"):
        if key not in attrs:
            continue
        raw = str(attrs[key]).strip()
        if raw in ("", "0", "false", "False", "FALSE"):
            return 0, []
        if raw in _TRUTHY:
            return 1, [attrs.get("id", "trip")]
        try:
            n = int(float(raw))
            return n, [attrs.get("id", "trip")] * max(0, n)
        except ValueError:
            return 1, [attrs.get("id", "trip")]
    return None, []


def audit_tripinfo_row(attrs: dict[str, str], *, is_probe: bool = True) -> TeleportAudit:
    count, ids = _tripinfo_teleport_known(attrs)
    reroute: int | None = None
    if "rerouteNo" in attrs:
        try:
            reroute = int(float(attrs["rerouteNo"]))
        except ValueError:
            reroute = None
    notes: list[str] = []
    if count is None:
        notes.append("teleport_attribute_missing_not_assumed_zero")
        valid = not is_probe  # background may be inconclusive; probes require evidence
        reason = "" if valid else "probe_teleport_unknown"
    elif count > 0:
        valid = False
        reason = "probe_teleport_invalid" if is_probe else "teleport_detected"
        notes.append(f"teleport_count={count}")
    else:
        valid = True
        reason = ""
    return TeleportAudit(
        source="tripinfo",
        teleport_count=count,
        teleport_event_ids=ids,
        reroute_count=reroute,
        valid=valid,
        invalid_reason=reason,
        notes=notes,
    )


def parse_summary_teleport_max(summary_path: Path) -> TeleportAudit:
    """Parse SUMO summary step teleports attribute (background runs)."""
    if not summary_path.is_file():
        return TeleportAudit("summary", None, invalid_reason="missing_summary", notes=["file_not_found"])
    try:
        root = ET.parse(summary_path).getroot()
    except ET.ParseError as e:
        return TeleportAudit("summary", None, invalid_reason="parse_error", notes=[str(e)])
    max_t = None
    for step in root.findall(".//step"):
        if "teleports" not in step.attrib:
            continue
        try:
            v = int(float(step.attrib["teleports"]))
        except ValueError:
            continue
        max_t = v if max_t is None else max(max_t, v)
    if max_t is None:
        return TeleportAudit(
            "summary",
            None,
            notes=["no_teleports_attribute_in_summary"],
        )
    return TeleportAudit(
        source="summary",
        teleport_count=max_t,
        valid=max_t == 0,
        invalid_reason="" if max_t == 0 else "background_teleport_events",
        notes=[f"max_step_teleports={max_t}"],
    )


_TELEPORT_LOG = re.compile(r"teleporting\s+vehicle\s+'([^']+)'", re.I)
_TELEPORT_XML = re.compile(r"<teleport\s", re.I)


def parse_log_teleport_events(log_text: str) -> TeleportAudit:
    ids = _TELEPORT_LOG.findall(log_text)
    if not ids and _TELEPORT_XML.search(log_text):
        ids = ["log_teleport_xml"]
    if not ids:
        return TeleportAudit("log", 0, valid=True)
    return TeleportAudit(
        source="log",
        teleport_count=len(ids),
        teleport_event_ids=ids,
        valid=False,
        invalid_reason="teleport_in_log",
    )


def parse_vehroute_teleports(path: Path) -> TeleportAudit:
    if not path.is_file():
        return TeleportAudit("vehroute", None, notes=["file_not_found"])
    text = path.read_text(encoding="utf-8", errors="replace")
    if "<teleport" not in text.lower():
        return TeleportAudit("vehroute", None, invalid_reason="vehroute_silence_is_unknown")
    root = ET.fromstring(text)
    ids = [el.attrib.get("id", "?") for el in root.iter() if el.tag.lower() == "teleport"]
    return TeleportAudit(
        source="vehroute",
        teleport_count=len(ids) or 1,
        teleport_event_ids=ids,
        valid=False,
        invalid_reason="teleport_in_route_trace",
    )


def classify_probe_completion(
    *,
    completed: bool,
    duration_s: float | None,
    arrival_s: float | None,
    teleport: TeleportAudit,
) -> dict[str, Any]:
    """Valid probe requires finite outcomes, no unaccounted teleport, explicit teleport evidence."""
    reasons: list[str] = []
    if not completed:
        reasons.append("incomplete_trip")
    if duration_s is None or not math.isfinite(duration_s) or duration_s <= 0:
        reasons.append("invalid_duration")
    if arrival_s is None or not math.isfinite(arrival_s) or arrival_s < 0:
        reasons.append("invalid_arrival")
    if not teleport.valid:
        if teleport.invalid_reason:
            reasons.append(teleport.invalid_reason)
        elif teleport.teleport_count is None:
            reasons.append("probe_teleport_unknown")
    ok = len(reasons) == 0
    return {
        "valid": ok,
        "reasons": reasons,
        "teleport_count": teleport.teleport_count,
        "teleport_event_ids": teleport.teleport_event_ids,
    }


def audit_tripinfo_file(path: Path, *, vehicle_prefix: str | None = None, is_probe: bool = True) -> list[TeleportAudit]:
    if not path.is_file():
        return []
    root = ET.parse(path).getroot()
    out: list[TeleportAudit] = []
    for trip in root.findall("tripinfo"):
        attrs = dict(trip.attrib)
        vid = attrs.get("id", "")
        if vehicle_prefix and not str(vid).startswith(vehicle_prefix):
            continue
        out.append(audit_tripinfo_row(attrs, is_probe=is_probe))
    return out
