"""Build the pinned metric deposit used by the study-area map (F01).

Offline inputs:
  * the Casablanca-SUMO v2.2 network (local, not redistributed);
  * results/source/prior/osm_coastline_casablanca.json, a pinned Overpass
    response containing OpenStreetMap natural=coastline ways;
  * results/source/prior/network_display.json (analysed network, origins,
    charging approach proxies and corridors).

The SUMO plane is WGS 84 / UTM zone 29N translated by the network offset, so
all output coordinates are metric and undistorted. Requires pyproj, which is
only needed to rebuild this deposit, not to render the figure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from pyproj import CRS, Proj, Transformer

ROOT = Path(__file__).resolve().parents[1]
PRIOR = ROOT / "results/source/prior"
NET = ROOT / "datasets/casablanca_sumo/extracted/Casablanca-SUMO-v2.2/network/casablanca_real.net.xml"
COAST = PRIOR / "osm_coastline_casablanca.json"
DISPLAY = PRIOR / "network_display.json"
OUT = PRIOR / "study_area_map.json"

NET_OFFSET = (-624643.53, -3711022.66)
PROJ = "+proj=utm +zone=29 +ellps=WGS84 +datum=WGS84 +units=m +no_defs"
EXTENT = (0.0, 6000.0, 800.0, 10400.0)
CLASSES = {
    "highway.trunk": "arterial",
    "highway.primary": "arterial",
    "highway.secondary": "collector",
    "highway.tertiary": "collector",
    "highway.residential": "local",
}
SHORT = {1: "Afriquia Panoramique", 2: "Marina Shopping", 3: "Massira Corner"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def simplify(points, tol):
    if len(points) < 3:
        return points
    (x0, y0), (x1, y1) = points[0], points[-1]
    dx, dy = x1 - x0, y1 - y0
    norm = math.hypot(dx, dy)
    best, index = -1.0, 0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        d = abs(dy * px - dx * py + x1 * y0 - y1 * x0) / norm if norm else math.hypot(px - x0, py - y0)
        if d > best:
            best, index = d, i
    if best <= tol:
        return [points[0], points[-1]]
    return simplify(points[: index + 1], tol)[:-1] + simplify(points[index:], tol)


def inside(points, margin=200.0):
    x0, x1, y0, y1 = EXTENT
    return any(x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin for x, y in points)


def context_roads(net: Path):
    seen, roads = set(), {"arterial": [], "collector": [], "local": []}
    for _, el in ET.iterparse(net, events=("end",)):
        if el.tag != "edge":
            if el.tag in ("junction", "connection", "tlLogic", "request"):
                el.clear()
            continue
        cls = CLASSES.get(el.get("type") or "")
        if el.get("function") == "internal" or cls is None:
            el.clear()
            continue
        eid = el.get("id")
        key = eid[1:] if eid.startswith("-") else eid
        lane = el.find("lane")
        if key in seen or lane is None:
            el.clear()
            continue
        seen.add(key)
        pts = [tuple(map(float, p.split(","))) for p in lane.get("shape").split()]
        if inside(pts):
            roads[cls].append([[round(x), round(y)] for x, y in simplify(pts, 2.0)])
        el.clear()
    return roads


def coastline(raw: dict, to_utm):
    ways = {w["id"]: w for w in raw["elements"]}
    by_first = {w["nodes"][0]: w for w in ways.values()}
    ends = {w["nodes"][-1] for w in ways.values()}
    start = [w for w in ways.values() if w["nodes"][0] not in ends]
    assert len(start) == 1, "coastline ways do not form one open chain"
    chain, order, way = [], [], start[0]
    while way is not None:
        order.append(way["id"])
        pts = [to_utm.transform(p["lon"], p["lat"]) for p in way["geometry"]]
        pts = [(x + NET_OFFSET[0], y + NET_OFFSET[1]) for x, y in pts]
        chain.extend(pts if not chain else pts[1:])
        way = by_first.get(way["nodes"][-1])
    assert len(order) == len(ways), "coastline chain is incomplete"
    line = [[round(x, 1), round(y, 1)] for x, y in chain]
    # OpenStreetMap coastlines keep land on the left; this chain runs east to west, so the sea lies north.
    assert line[0][0] > line[-1][0]
    top = max(y for _, y in line) + 5000.0
    sea = line + [[line[-1][0], top], [line[0][0], top]]
    return order, line, sea


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--net", type=Path, default=NET)
    args = parser.parse_args()

    crs = CRS.from_proj4(PROJ)
    to_utm = Transformer.from_crs(CRS.from_epsg(4326), crs, always_xy=True)
    to_ll = Transformer.from_crs(crs, CRS.from_epsg(4326), always_xy=True)

    def sumo_from_ll(lon, lat):
        x, y = to_utm.transform(lon, lat)
        return x + NET_OFFSET[0], y + NET_OFFSET[1]

    def ll_from_sumo(x, y):
        return to_ll.transform(x - NET_OFFSET[0], y - NET_OFFSET[1])

    display = json.loads(DISPLAY.read_text(encoding="utf-8"))
    raw = json.loads(COAST.read_text(encoding="utf-8"))
    order, line, sea = coastline(raw, to_utm)
    roads = context_roads(args.net)

    x0, x1, y0, y1 = EXTENT
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    lon_c, lat_c = ll_from_sumo(cx, cy)
    nx, ny = sumo_from_ll(lon_c, lat_c + 0.01)
    convergence = math.degrees(math.atan2(nx - cx, ny - cy))
    factors = Proj(PROJ).get_factors(lon_c, lat_c)
    assert abs(abs(factors.meridian_convergence) - abs(convergence)) < 0.01
    scale_factor = factors.meridional_scale

    lon_ticks, lat_ticks = [], []
    lon_lo, _ = ll_from_sumo(x0, y0)
    lon_hi, _ = ll_from_sumo(x1, y0)
    for k in range(math.ceil(lon_lo / 0.02), math.floor(lon_hi / 0.02) + 1):
        lon = round(k * 0.02, 2)
        lo, hi = x0 - 2000, x1 + 2000
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ll_from_sumo(mid, y0)[0] < lon else (lo, mid)
        lon_ticks.append([f"{abs(lon):.2f}°W", round(lo, 1)])
    _, lat_lo = ll_from_sumo(x0, y0)
    _, lat_hi = ll_from_sumo(x0, y1)
    for k in range(math.ceil(lat_lo / 0.02), math.floor(lat_hi / 0.02) + 1):
        lat = round(k * 0.02, 2)
        lo, hi = y0 - 2000, y1 + 2000
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ll_from_sumo(x0, mid)[1] < lat else (lo, mid)
        lat_ticks.append([f"{lat:.2f}°N", round(lo, 1)])

    stations = [
        {"id": f"S{i}", "name": st["name"], "short_name": SHORT[i], "edge": st["edge"],
         "xy": [round(v, 1) for v in st["xy"]], "source": st.get("source")}
        for i, st in enumerate(display["stations"], 1)
    ]
    origins = [
        {"id": f"O{i}", "edge": edge, "xy": [round(v, 1) for v in display["shapes"][edge][0]]}
        for i, edge in enumerate(display["origins"], 1)
    ]
    corridors = {
        key: {"edges": item["edges"], "length_m": item.get("length_m"),
              "polylines": [[[round(x, 1), round(y, 1)] for x, y in display["shapes"][e]] for e in item["edges"]]}
        for key, item in display["corridors"].items()
    }

    out = {
        "schema": "dart-ev-study-area-map-v2",
        "crs": {
            "name": "WGS 84 / UTM zone 29N (EPSG:32629)",
            "plane": "SUMO network plane: UTM 29N easting/northing plus netOffset (metres, no rescaling)",
            "projParameter": PROJ,
            "netOffset": list(NET_OFFSET),
            "map_centre_lonlat": [round(lon_c, 6), round(lat_c, 6)],
            "grid_convergence_deg": round(convergence, 3),
            "scale_factor_centre": round(scale_factor, 5),
        },
        "extent_m": list(EXTENT),
        "graticule": {"lon": lon_ticks, "lat": lat_ticks},
        "coastline": line,
        "sea_polygon": sea,
        "context_roads": roads,
        "origins": origins,
        "stations": stations,
        "corridors": corridors,
        "sources": {
            "roads": {
                "dataset": "Casablanca-SUMO v2.2 network (OpenStreetMap-derived), CC BY 4.0",
                "file": "casablanca_real.net.xml",
                "sha256": sha256(args.net),
                "classes": CLASSES,
                "processing": "one geometry per two-way road, first lane shape, Douglas-Peucker 2 m, rounded to 1 m",
            },
            "coastline": {
                "dataset": "OpenStreetMap natural=coastline ways, ODbL",
                "file": COAST.relative_to(ROOT).as_posix(),
                "sha256": sha256(COAST),
                "osm_base": raw.get("osm3s", {}).get("timestamp_osm_base"),
                "way_ids_east_to_west": order,
            },
            "study": {"file": DISPLAY.relative_to(ROOT).as_posix(), "sha256": sha256(DISPLAY)},
            "attribution": "Roads: Casablanca-SUMO v2.2 (CC BY 4.0), derived from OpenStreetMap. "
                           "Coastline: © OpenStreetMap contributors (ODbL).",
        },
    }
    OUT.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print("wrote", OUT.relative_to(ROOT), OUT.stat().st_size, "bytes",
          {k: len(v) for k, v in roads.items()}, "convergence", round(convergence, 3),
          "scale", round(scale_factor, 5), "lon ticks", lon_ticks, "lat ticks", lat_ticks)
    for o in origins:
        print(o["id"], o["xy"])
    for s in stations:
        print(s["id"], s["short_name"], s["xy"])


if __name__ == "__main__":
    main()
