"""Final scientific validation: energy binding, discretization, model sensitivity.

Historical campaigns are read, never rewritten. Origins are frozen from free-flow
geometry before any energy threshold is computed.
"""

from __future__ import annotations

import hashlib
import heapq
import json
import math
from pathlib import Path

from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.realism.fair_campaign import topology_with_origins
from dart_ev.realism.online import OnlineFootprint
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "final_scientific_validation"
PROTOCOL = OUT / "protocol.json"
ORIGINS = OUT / "origins_frozen.json"

PLACEMENT_SEED = 2026120401
ORIGIN_SEED = 2026122901
ISSUE = 900
CAPACITY_WH = 26800.0
RESERVE_WH = 1340.0
TICKS = 10

# Validation origins A-H from the earlier block design. Recorded only as a
# distance screen; they are not the frozen sensitivity panel because every one
# lies within 118 s free-flow of a curated access proxy.
VALIDATION_ORIGINS = [
    "1499532548", "1499522986", "1499518741", "392582856",
    "1499520886", "1499538401", "1499535070", "1499531309",
]


def _sha_rank(edge: str) -> str:
    return hashlib.sha256(f"{ORIGIN_SEED}|{edge}".encode()).hexdigest()


def _midpoint(road) -> tuple[float, float]:
    pts = road[2]
    x, y = pts[len(pts) // 2]
    return float(x), float(y)


def _adjacency(topology):
    roads, turns = topology["roads"], topology["turns"]
    adj = {}
    for edge, succ in turns.items():
        speed = max(float(roads[edge][1]), 0.1)
        adj[edge] = [(child, float(roads[edge][0]) / speed) for child in succ]
    return adj


def nearest_site_free_flow(adj, sites, source):
    dist = {source: 0.0}
    queue = [(0.0, source)]
    while queue:
        cost, edge = heapq.heappop(queue)
        if cost != dist.get(edge):
            continue
        if edge in sites:
            return cost
        for child, weight in adj.get(edge, ()):
            nxt = cost + weight
            if nxt < dist.get(child, math.inf):
                dist[child] = nxt
                heapq.heappush(queue, (nxt, child))
    return None


def select_origins(topology) -> dict:
    """Distance-stratified origins. Uses free-flow time only. No energy query."""
    sites = {row["edge"] for row in topology["stations"]}
    adj = _adjacency(topology)
    buckets = {"near": [], "mid": [], "far": []}
    unreachable = []
    for edge, road in topology["roads"].items():
        if edge in sites or float(road[0]) < 80.0:
            continue
        seconds = nearest_site_free_flow(adj, sites, edge)
        if seconds is None:
            unreachable.append(edge)
            continue
        if seconds <= 60.0:
            buckets["near"].append((seconds, edge))
        elif seconds <= 150.0:
            buckets["mid"].append((seconds, edge))
        else:
            buckets["far"].append((seconds, edge))
    chosen = []
    chosen_xy = []

    def take(name, count):
        ranked = sorted(buckets[name], key=lambda item: _sha_rank(item[1]))
        picked = []
        for seconds, edge in ranked:
            xy = _midpoint(topology["roads"][edge])
            if any(math.hypot(xy[0] - px, xy[1] - py) < 400.0 for px, py in chosen_xy):
                continue
            picked.append({
                "origin": edge,
                "stratum": name,
                "free_flow_nearest_site_s": round(seconds, 3),
                "midpoint_xy": [round(xy[0], 3), round(xy[1], 3)],
            })
            chosen_xy.append(xy)
            if len(picked) == count:
                break
        if len(picked) < count:
            raise RuntimeError(f"stratum {name} produced {len(picked)} origins, need {count}")
        return picked

    # Two near, three intermediate, three far. Far is free-flow > 150 s because
    # the network has no edge whose free-flow time to the nearest proxy exceeds 300 s.
    chosen.extend(take("near", 2))
    chosen.extend(take("mid", 3))
    chosen.extend(take("far", 3))
    validation_screen = []
    for edge in VALIDATION_ORIGINS:
        seconds = nearest_site_free_flow(adj, sites, edge)
        validation_screen.append({
            "origin": edge,
            "free_flow_nearest_site_s": None if seconds is None else round(seconds, 3),
        })
    return {
        "rule": (
            "Candidates are road edges of length at least 80 m that are not curated "
            "access-proxy edges and that have a free-flow path to at least one proxy. "
            "Distance is free-flow shortest-path time on legal turns, with no battery "
            "and no energy threshold. Strata: near <= 60 s, mid (60, 150] s, far > 150 s. "
            "Within each stratum, edges are ordered by sha256(seed|edge). An edge is "
            "skipped if its midpoint is within 400 m of an already selected origin. "
            "Counts: 2 near, 3 mid, 3 far. Selection finished before any energy threshold."
        ),
        "seed": ORIGIN_SEED,
        "placement_seed": PLACEMENT_SEED,
        "stratum_counts_available": {key: len(val) for key, val in buckets.items()},
        "unreachable_candidates": len(unreachable),
        "origins": chosen,
        "validation_origin_screen": validation_screen,
        "validation_origins_used_for_sensitivity": False,
        "validation_origin_reason": (
            "All eight earlier validation origins have free-flow nearest-proxy times "
            "of at most 118 s, so they do not include the far stratum required here."
        ),
    }


def freeze() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    if ORIGINS.exists() or PROTOCOL.exists():
        raise SystemExit("freeze files already exist; refusing to replace a frozen panel")
    ctx = build_context()
    base, placement = _site_topology(ctx, 3, PLACEMENT_SEED)
    selected = select_origins(base)
    origins = [row["origin"] for row in selected["origins"]]
    topo = topology_with_origins(base, origins)
    OnlineFootprint(topo)  # confirm the selected edges are routable nodes
    protocol = {
        "id": "flagship-final-scientific-validation",
        "status": "frozen-before-energy-outcomes",
        "algorithm_unchanged": True,
        "issue_s": ISSUE,
        "placement_seed": PLACEMENT_SEED,
        "sites": 3,
        "site_inventory": "three curated charging-site access proxies",
        "k": 2,
        "capacity_wh": CAPACITY_WH,
        "reserve_wh": RESERVE_WH,
        "energy_ticks_per_wh": TICKS,
        "nominal_step_s": 5,
        "conditions": ["normal", "rush_hour"],
        "origins": origins,
        "experiment_a": {
            "reuse": "results/flagship/final_eval/run_final_eval/accessibility_corrected.json",
            "time_only": "distinct terminals reachable on the expanded graph, ignoring battery",
            "charge_6_5_percent_wh": 0.065 * CAPACITY_WH,
            "longer_horizons_matched": "B00 four origins where deposited thresholds exist",
        },
        "experiment_b": {
            "steps_s": [1, 2, 5],
            "horizon_s": 300,
            "single_origin_builds": True,
            "energy_units": [10, 1],
            "reference_step_s": 1,
        },
        "experiment_c": {
            "step_s": 5,
            "horizon_s": 300,
            "one_factor": [
                {"name": "load_plus_100kg", "mass_kg": 1115.0},
                {"name": "load_plus_200kg", "mass_kg": 1215.0},
                {"name": "aux_400w", "auxiliary_w": 400.0},
                {"name": "aux_1600w", "auxiliary_w": 1600.0},
                {"name": "regen_0_50", "recuperation_efficiency": 0.50},
                {"name": "regen_0_80", "recuperation_efficiency": 0.80},
                {"name": "reserve_3pct", "reserve_wh": 804.0},
                {"name": "reserve_10pct", "reserve_wh": 2680.0},
                {"name": "forecast_time_x1_10", "travel_time_factor": 1.10},
            ],
            "justification": (
                "Nominal vehicle is the active experiment.yaml model: 1015 kg, 800 W, "
                "recuperation 0.65, reserve 1340 Wh (5% of 26800 Wh). +100 kg and +200 kg "
                "are about 10% and 20% payload. 400 W and 1600 W bracket the nominal "
                "auxiliary load. Recuperation 0.50 and 0.80 bracket 0.65. Reserve 3% and "
                "10% are policy alternatives, not consumption-model changes. The 1.10 "
                "travel-time factor lengthens predicted road and connector times, so both "
                "arrival time and duration-dependent energy change together."
            ),
        },
        "experiment_d": {
            "case_rule": (
                "First four frozen origins, ranks 1 and 2, normal and rush hour, 16 cases. "
                "Deadline schedule 300 s then 600 s then 900 s if the rank has no witness. "
                "No substitute origin. Validation seeds normal 691101 and rush_hour 691105, "
                "which are not fitting seeds. Charges are threshold +/- 50 Wh when both "
                "lie in [reserve, capacity]; otherwise the admissible boundary is recorded."
            ),
            "fitting_seeds_excluded": [691001, 691003, 691005, 691007],
            "validation_seeds": {"normal": 691101, "rush_hour": 691105},
            "offset_wh": 50,
        },
        "experiment_e": {
            "decision": "pending-inspection",
            "historical_reserve_wh_field": 5.0,
            "historical_reserve_interpretation": (
                "InTAS config stores reserve_wh=5.0 with energy_ticks_per_wh=10, so the "
                "historical reserve is 5 Wh, not 5% of capacity and not 1340 Wh."
            ),
        },
        "placement": placement,
    }
    write_lf_json(ORIGINS, selected)
    write_lf_json(PROTOCOL, protocol)
    return {"origins": origins, "strata": selected["stratum_counts_available"]}


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2))
