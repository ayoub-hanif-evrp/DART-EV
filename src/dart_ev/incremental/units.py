"""Explicit energy-unit boundary between solver ticks and exported Wh.

The geographic model quantizes energy into integer ticks
(``energy_ticks_per_wh: 10`` in ``configs/corrected_protocol.yaml``, so one
tick is 0.1 Wh; internal capacity 268,000 ticks = 26,800 Wh, reserve
13,400 ticks = 1,340 Wh).  Frozen solver modules keep their legacy
internal field names (several are named ``*_wh`` while holding ticks);
that legacy internal API is documented in ``docs/model_contract.md`` and
must never be exported directly.  Everything that leaves the solver for
evidence, tables or figures crosses this module exactly once and carries
the schema block produced by :func:`energy_schema`.

Generic tiny graphs may use a different scale (including 1); the scale is
always an explicit parameter here, never a hard-coded divisor.
"""

from math import isfinite

SCHEMA_VERSION = 1
ENERGY_UNIT = "Wh"


def require_ticks_per_wh(value):
    """Validate a ticks-per-Wh scale (positive integer) or fail fast."""
    if isinstance(value, bool) or int(value) != value or int(value) < 1:
        raise ValueError(f"invalid ticks-per-Wh scale: {value!r}")
    return int(value)


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return value


def ticks_to_wh(value_ticks, ticks_per_wh):
    """Convert internal integer ticks to physical Wh (None stays None)."""
    scale = require_ticks_per_wh(ticks_per_wh)
    if value_ticks is None:
        return None
    _number(value_ticks, "value_ticks")
    result = value_ticks / scale
    return int(result) if result == int(result) else result


def wh_to_ticks(value_wh, ticks_per_wh):
    """Convert physical Wh to ticks; fail if not representable exactly."""
    scale = require_ticks_per_wh(ticks_per_wh)
    if value_wh is None:
        return None
    _number(value_wh, "value_wh")
    ticks = value_wh * scale
    if abs(ticks - round(ticks)) > 1e-6:
        raise ValueError(f"{value_wh} Wh is not representable at {scale} ticks/Wh")
    return int(round(ticks))


def soc_fraction(charge_wh, capacity_wh):
    """Starting-charge fraction from physical quantities, validated."""
    _number(charge_wh, "charge_wh")
    _number(capacity_wh, "capacity_wh")
    if capacity_wh <= 0:
        raise ValueError("capacity_wh must be positive")
    if not 0 <= charge_wh <= capacity_wh:
        raise ValueError(f"charge {charge_wh} Wh outside [0, {capacity_wh}] Wh")
    return charge_wh / capacity_wh


def require_threshold_wh(value_wh, capacity_wh, reserve_wh):
    """Validate an exported threshold: absent, or reserve <= value <= capacity."""
    _number(capacity_wh, "capacity_wh")
    _number(reserve_wh, "reserve_wh")
    if not 0 <= reserve_wh <= capacity_wh:
        raise ValueError("reserve_wh must lie in [0, capacity_wh]")
    if value_wh is None:
        return None
    _number(value_wh, "threshold_wh")
    if not reserve_wh <= value_wh <= capacity_wh:
        raise ValueError(
            f"threshold {value_wh} Wh outside [{reserve_wh}, {capacity_wh}] Wh")
    return value_wh


def energy_schema(*, ticks_per_wh, capacity_wh, reserve_wh, source_file=None,
                  source_sha256=None, note=None):
    """Schema block stamped on every exported geographic evidence dataset."""
    scale = require_ticks_per_wh(ticks_per_wh)
    require_threshold_wh(reserve_wh, capacity_wh, reserve_wh)
    block = {"schema_version": SCHEMA_VERSION, "energy_unit": ENERGY_UNIT,
             "ticks_per_wh": scale, "capacity_wh": capacity_wh, "reserve_wh": reserve_wh}
    if source_file is not None:
        block["source_file"] = source_file
    if source_sha256 is not None:
        block["source_sha256"] = source_sha256
    if note is not None:
        block["note"] = note
    return block


def require_energy_schema(block, *, ticks_per_wh=None):
    """Fail fast unless ``block`` is a valid Wh export schema."""
    if not isinstance(block, dict):
        raise ValueError("missing energy-units schema block")
    if block.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported energy schema version: {block.get('schema_version')!r}")
    if block.get("energy_unit") != ENERGY_UNIT:
        raise ValueError(f"energy unit must be {ENERGY_UNIT!r}, got {block.get('energy_unit')!r}")
    scale = require_ticks_per_wh(block.get("ticks_per_wh"))
    if ticks_per_wh is not None and scale != require_ticks_per_wh(ticks_per_wh):
        raise ValueError(f"ticks-per-Wh mismatch: {scale} != {ticks_per_wh}")
    require_threshold_wh(block.get("reserve_wh"), block.get("capacity_wh"),
                         block.get("reserve_wh"))
    return block
