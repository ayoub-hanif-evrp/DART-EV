"""WGS84 ↔ SUMO coordinate helpers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sumolib.net.net as sumonet

try:
    import sumolib
except ImportError:
    sumolib = None  # type: ignore[assignment]


@dataclass(frozen=True)
class LonLat:
    lon: float
    lat: float


@dataclass(frozen=True)
class SumoXY:
    x: float
    y: float


def net_projection(net: "sumonet.Net") -> tuple:
    """Return pyproj transformer-compatible info from sumolib net."""
    proj = net.getProjection()
    return proj


def lonlat_to_sumo(net: "sumonet.Net", lon: float, lat: float) -> SumoXY:
    """Convert WGS84 lon/lat to SUMO cartesian using the network's official projection."""
    if sumolib is None:
        raise ImportError("sumolib required")
    # Official sumolib Net method (preferred over obsolete sumolib.geo helpers).
    x, y = net.convertLonLat2XY(lon, lat)
    return SumoXY(x=float(x), y=float(y))


def sumo_to_lonlat(net: "sumonet.Net", x: float, y: float) -> LonLat:
    if sumolib is None:
        raise ImportError("sumolib required")
    lon, lat = net.convertXY2LonLat(x, y)
    return LonLat(lon=float(lon), lat=float(lat))