"""One-shot builder for the pinned lon/lat study-map deposit (offline)."""

from pathlib import Path
import json
import math

from pyproj import CRS, Transformer

ROOT = Path(__file__).resolve().parents[1]
src = json.loads((ROOT / "results/source/prior/network_display.json").read_text(encoding="utf-8"))
net_offset = (-624643.53, -3711022.66)
proj = "+proj=utm +zone=29 +ellps=WGS84 +datum=WGS84 +units=m +no_defs"
to_ll = Transformer.from_crs(CRS.from_proj4(proj), CRS.from_epsg(4326), always_xy=True)


def xy_to_lonlat(x, y):
    east = x - net_offset[0]
    north = y - net_offset[1]
    lon, lat = to_ll.transform(east, north)
    return [float(lon), float(lat)]


listings = {
    "Afriquia Panoramique Ain Chock (FastVolt)": (-7.6223219, 33.5496324),
    "Marina Shopping (FastVolt)": (-7.6206498, 33.6068698),
    "Massira Corner (PlugShare listing)": (-7.638276480138303, 33.58645456210393),
}
print("Station snap vs listing:")
for st in src["stations"]:
    lon, lat = xy_to_lonlat(*st["xy"])
    ref = listings[st["name"]]
    dlon = (lon - ref[0]) * 111000 * math.cos(math.radians(lat))
    dlat = (lat - ref[1]) * 111000
    print(st["name"][:32], round(lon, 6), round(lat, 6), "d_m~", round(math.hypot(dlon, dlat), 1))

shapes = {eid: [xy_to_lonlat(x, y) for x, y in poly] for eid, poly in src["shapes"].items()}
x0, y0, x1, y1 = src["bounds"]
corners = [xy_to_lonlat(x0, y0), xy_to_lonlat(x1, y0), xy_to_lonlat(x1, y1), xy_to_lonlat(x0, y1)]
lons = [c[0] for c in corners]
lats = [c[1] for c in corners]
bounds_ll = [min(lons), min(lats), max(lons), max(lats)]
city = [-7.656712, 33.531236, -7.542799, 33.619684]

stations = []
shorts = {1: "Afriquia Panoramique", 2: "Marina Shopping", 3: "Massira Corner"}
for i, st in enumerate(src["stations"], 1):
    lon, lat = xy_to_lonlat(*st["xy"])
    stations.append({
        "id": f"S{i}",
        "name": st["name"],
        "short_name": shorts[i],
        "lonlat": [lon, lat],
        "edge": st["edge"],
    })

origins = []
for i, edge in enumerate(src["origins"], 1):
    lon, lat = xy_to_lonlat(*src["shapes"][edge][0])
    origins.append({"id": f"O{i}", "edge": edge, "lonlat": [lon, lat]})

corridors = {}
for key, item in src["corridors"].items():
    corridors[key] = {
        "edges": item["edges"],
        "speed_mps": item.get("speed"),
        "length_m": item.get("length_m"),
        "polylines": [shapes[e] for e in item["edges"]],
    }

assert bounds_ll[3] > bounds_ll[1], "north/south inverted"
lon0, lat0 = xy_to_lonlat(x0 + 500, y0 + 500)
lon1, lat1 = xy_to_lonlat(x0 + 500, y0 + 1500)
print("1 km north projected ~", round((lat1 - lat0) * 111000, 1), "m")

out = {
    "schema": "dart-ev-study-map-lonlat-v1",
    "source": "results/source/prior/network_display.json",
    "network_sha256": src.get("network_sha256"),
    "projection": {
        "projParameter": proj,
        "netOffset": list(net_offset),
        "convention": "utm_xy = sumo_xy - netOffset; lonlat = inv_utm(utm_xy)",
        "geometry_source": "Casablanca-SUMO v2.2 (OSM-derived, CC BY 4.0)",
        "city_origBoundary": city,
    },
    "bounds_lonlat": bounds_ll,
    "bounds_sumo_m": src["bounds"],
    "n_roads": src["n_roads"],
    "full_passenger_roads": src.get("full_passenger_roads"),
    "shapes_lonlat": shapes,
    "stations": stations,
    "origins": origins,
    "corridors": corridors,
}
path = ROOT / "results/source/prior/study_map_lonlat.json"
path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
print("wrote", path, "bytes", path.stat().st_size)
