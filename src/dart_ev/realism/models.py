"""Causal movement durations and continuous-boundary signed Wh forecasts."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import math
from statistics import median

from dart_ev.incremental.energy import reverse_steps
from dart_ev.incremental.forecast import energy_samples as legacy_energy

METHODS = {
    "old": ("old", "reset", 10),
    "free_distance": ("free", "distance", 2),
    "historical_distance": ("historical", "distance", 2),
    "historical_motion": ("historical", "motion", 2),
    "recent_motion": ("recent", "motion", 2),
    "recent_reset": ("recent", "reset", 2),
}


@dataclass(frozen=True, slots=True)
class Travel:
    road: float
    internal: float
    tier: str
    support: int
    recent: int


def collect(rows, periods, *, cutoff=None, window=None):
    """Tabulate only completed and causal movement pairs for the requested view."""
    table = defaultdict(lambda: [0, 0., 0.])
    for source, target, begin, edge_end, end in rows:
        if cutoff is not None and (end > cutoff or end <= cutoff - window):
            continue
        for key in ((source, target, begin // periods), (source, target, -1),
                    (source, "", begin // periods), (source, "", -1)):
            row = table[key]
            row[0] += 1
            row[1] += edge_end - begin
            row[2] += end - edge_end
    return dict(table)


def fit_motion(cases, topology):
    """Fit fixed location boundary speeds and slow-movement stop fractions."""
    boundary_obs = defaultdict(list)
    fractions, waits = defaultdict(list), defaultdict(list)
    stats = defaultdict(int)
    for case in cases:
        if case["status"] != "valid":
            continue
        condition = case["condition"]
        waits[condition].append(max(0, case["summary"]["wait_s"]))
        last_edge = None
        active = []
        def finalize():
            if not active or last_edge not in topology["roads"]:
                return
            length, limit, *_ = topology["roads"][last_edge]
            if len(active) >= 3 and len(active) > 2 * length / limit:
                fractions[condition].append(sum(speed < .1 for speed in active)/len(active))
        first = True
        for _, lane, _, speed, _, *_ in case["ticks"]:
            edge = lane.rsplit("_", 1)[0]
            if edge != last_edge:
                finalize()
                active.clear()
                if not edge.startswith(":") and edge in topology["roads"] and not first:
                    boundary_obs[edge].append(speed)
                    stats["external_entries"] += 1
                first = False
                last_edge = edge
            active.append(speed)
        finalize()
    ratios = [v / topology["roads"][edge][1] for edge, values in boundary_obs.items() for v in values]
    shared = max(.25, min(.9, median(ratios))) if ratios else .55
    by_edge = {}
    for edge, road in topology["roads"].items():
        support = len(boundary_obs[edge])
        by_edge[edge] = min(road[1], (sum(boundary_obs[edge]) + 4 * road[1] * shared) / (4 + support))
    return {
        "boundary_mps": by_edge, "boundary_observed_roads": sum(bool(v) for v in boundary_obs.values()),
        "median_entry_speed_ratio": shared, "external_entries": stats["external_entries"],
        "dwell_fraction": {key: min(.5, median(value)) for key, value in fractions.items()},
        "insertion_s": {key: median(value) for key, value in waits.items()},
        "valid_probes": sum(case["status"] == "valid" for case in cases),
    }


def quantized(values, units):
    return tuple(math.floor(value * units + .5) for value in values)


def signed_work(length, duration, entry, exit_speed, speed_limit, dwell_fraction, vehicle):
    """Signed work with continuous interfaces and a coarse within-movement profile.

    The interpolant is an energy surrogate. The end speed of one movement is
    exactly the initial speed of the next, including connectors.
    """
    if length == 0 and duration == 0:
        return ()
    average = length / max(.001, duration)
    pause = duration*dwell_fraction if length >= 18 and average < .45*speed_limit else 0
    moving_speed = min(speed_limit, length/max(.001, duration-pause))
    # Short unslowed map fragments share state speed and avoid artificial
    # repeated acceleration to a nominal average on each fragment.
    if length < 25 and pause == 0:
        speeds = (entry, exit_speed)
        fractions = (1.,)
    elif pause > 0:
        speeds = (entry, 0., moving_speed, exit_speed)
        fractions = (0., .6, .4)
    else:
        speeds = (entry, moving_speed, exit_speed)
        fractions = (.5, .5)
    mass = vehicle["mass_kg"]
    inertia = mass + vehicle["rotating_mass_kg"]
    aero = .5*1.225*vehicle["drag_coefficient"]*vehicle["resistance_area_m2"]
    roll = mass*9.80665*vehicle["rolling_coefficient"]
    drive = vehicle["propulsion_efficiency"]
    regen = vehicle["recuperation_efficiency"]
    aux = vehicle["auxiliary_w"]
    samples = []
    for idx, share in enumerate(fractions):
        before, after = speeds[idx:idx+2]
        kinetic = .5*inertia*(after*after-before*before)
        traction = (roll + aero*moving_speed*moving_speed)*length*share
        wheel_work = kinetic + traction
        electric_work = wheel_work*regen if wheel_work < 0 else wheel_work/drive
        samples.append((electric_work + aux*(duration-pause)*share)/3600)
        if idx == 0 and pause:
            samples.append(aux*pause/3600)
    return tuple(samples)


class Field:
    """Immutable traffic view for one issue and one condition."""

    def __init__(self, topology, config, vehicle, fit, observed, condition, issue, event=None):
        self.topology, self.config, self.vehicle = topology, config, vehicle
        self.hist = fit["traffic"][condition]
        self.motion = fit["motion"]
        self.condition, self.issue, self.event = condition, issue, event
        self.cutoff = issue - config["lag_s"]
        self.recent = collect(observed, config["bin_s"], cutoff=self.cutoff, window=config["recent_window_s"])
        self.units = config["energy_ticks_per_wh"]
        self._cached_travel = lru_cache(maxsize=100_000)(self._travel_tick)
        self._cached_work = lru_cache(maxsize=100_000)(self._work)

    def _travel_tick(self, edge, child, entry_bin, use_recent, active_event, model):
        metres, speed, _, _ = self.topology["roads"][edge]
        turn = self.topology["turns"].get(edge, {}).get(child, (0, 0, ()))
        free = metres/speed
        result = Travel(free, turn[1], "free_flow", 0, 0)
        if model != "free":
            minimum, strength = self.config["minimum_support"], self.config["prior_strength"]
            pair = self.hist.get((edge, child or "", entry_bin), (0, 0., 0.))
            edge_sample = self.hist.get((edge, "", entry_bin), (0, 0., 0.))
            pair_daily = self.hist.get((edge, child or "", -1), (0, 0., 0.))
            edge_daily = self.hist.get((edge, "", -1), (0, 0., 0.))
            if model == "old":
                if edge_sample[0] >= 3:
                    result = Travel(max(free, edge_sample[1]/edge_sample[0]), turn[1],
                                    "external_bin", edge_sample[0], 0)
            elif pair[0] >= minimum:
                prior = edge_sample[1]/edge_sample[0] if edge_sample[0] else free
                result = Travel(max(free, (pair[1]+strength*prior)/(pair[0]+strength)),
                                (pair[2]+strength*turn[1])/(pair[0]+strength), "turn_bin", pair[0], 0)
            elif edge_sample[0] >= minimum:
                result = Travel(max(free, edge_sample[1]/edge_sample[0]), turn[1],
                                "external_bin", edge_sample[0], 0)
            elif pair_daily[0] >= minimum:
                result = Travel(max(free, (pair_daily[1]+strength*free)/(pair_daily[0]+strength)),
                                (pair_daily[2]+strength*turn[1])/(pair_daily[0]+strength), "turn_pooled", pair_daily[0], 0)
            elif edge_daily[0] >= minimum:
                result = Travel(max(free, (edge_daily[1]+strength*free)/(edge_daily[0]+strength)), turn[1],
                                "external_pooled", edge_daily[0], 0)
            if use_recent and model in {"recent", "old"}:
                key = (edge, child or "", -1)
                recent = self.recent.get(key, (0, 0., 0.))
                if recent[0] < minimum or model == "old":
                    recent = self.recent.get((edge, "", -1), (0, 0., 0.))
                    if recent[0] >= minimum:
                        recent = recent[0], recent[1], result.internal*recent[0]
                if recent[0] >= (3 if model == "old" else minimum):
                    factor = .50 if model == "old" else recent[0]/(recent[0]+strength)
                    result = Travel(max(free, (1-factor)*result.road + factor*recent[1]/recent[0]),
                                    (1-factor)*result.internal + factor*recent[2]/recent[0],
                                    result.tier + "+recent", result.support, recent[0])
        if active_event:
            result = Travel(max(result.road, metres / self.event["speed"]), result.internal,
                            result.tier + "+planned", result.support, result.recent)
        if child is None and result.internal:
            result = Travel(result.road, 0., result.tier, result.support, result.recent)
        elif child is not None and result.internal < turn[1]:
            result = Travel(result.road, turn[1], result.tier, result.support, result.recent)
        return result

    def travel(self, edge, child, time, model):
        period = self.config["bin_s"]
        active = bool(self.event and edge in self.event["edges"] and self.event["on"] <= time < self.event["off"])
        return self._cached_travel(edge, child, int(time // period),
                                   self.issue <= time < self.issue + self.config["recent_horizon_s"], active, model)

    def _work(self, edge, child, travel, terminal, first, model):
        metres, limit, _, _ = self.topology["roads"][edge]
        start_speed = 0. if first else self.motion["boundary_mps"][edge]
        if terminal is not None:
            metres = terminal
        duration = travel.road * metres/self.topology["roads"][edge][0]
        length_internal = self.topology["turns"].get(edge, {}).get(child, (0, 0, ()))[0]
        exit_speed = self.motion["boundary_mps"][child] if child is not None else min(limit, metres / duration)
        connector_speed = min(exit_speed, length_internal / travel.internal) if length_internal and travel.internal else exit_speed
        dwell = self.motion["dwell_fraction"].get(self.condition, 0.)
        if model == "distance":
            samples = quantized([(metres+length_internal)*self.config["distance_wh_per_m"]], self.units)
        elif model == "reset":
            section = [(metres, metres / duration, duration)]
            if length_internal and travel.internal:
                section.append((length_internal, length_internal/travel.internal, travel.internal))
            samples = tuple(value*self.units for value in legacy_energy(
                section, self.vehicle, entry_speed=0 if first else 3., exit_speed=0 if terminal is not None else 3.
            ))
        else:
            samples_raw = signed_work(metres, duration, start_speed, connector_speed, limit, dwell, self.vehicle)
            if length_internal or travel.internal:
                samples_raw += signed_work(length_internal, travel.internal, connector_speed, exit_speed,
                                           max(1., connector_speed), 0., self.vehicle)
            samples = quantized(samples_raw, self.units)
        return duration, travel.internal, samples

    def movement(self, edge, child, clock, traffic, energy, terminal=None, first=False):
        insertion = self.motion["insertion_s"].get(self.condition, 0.) if first and traffic != "old" else 0.
        cost = self.travel(edge, child, clock + insertion, traffic)
        road, internal, samples = self._cached_work(edge, child, cost, terminal, first, energy)
        return road, internal, insertion, samples, cost.tier

    def path(self, edges, terminal, step, traffic, energy, initial_wh=None, *, details=False):
        clock, physical_time, samples = self.issue, 0., []
        road_time = internal_time = insertion = padding = 0.
        tiers = defaultdict(int)
        route_trace = []
        for i, edge in enumerate(edges):
            child = edges[i+1] if i+1 < len(edges) else None
            road, internal, wait, signed, label = self.movement(edge, child, clock, traffic, energy,
                                                              terminal if child is None else None, i == 0)
            duration = road + internal + wait
            rounded = snap(duration, step)
            road_time += road
            internal_time += internal
            insertion += wait
            padding += rounded-duration
            physical_time += duration
            if details:
                route_trace.append([edge, child, clock, road, internal, wait, rounded-duration, list(signed), label])
            clock += rounded
            samples.extend(signed)
            tiers[label] += 1
        reserve = int(self.config["reserve_wh"]*self.units)
        capacity = round(self.vehicle["capacity_wh"]*self.units)
        threshold = reverse_steps(samples, reserve, capacity, reserve)
        total, peak = 0, 0
        for value in samples:
            total += value
            peak = max(peak, total)
        minimum, final = None, None
        if initial_wh is not None:
            battery = minimum = round(initial_wh*self.units)
            for value in samples:
                battery = min(capacity, battery-value)
                minimum = min(minimum, battery)
            final = battery/self.units
            minimum /= self.units
        return {
            "elapsed_s": clock - self.issue, "unrounded_lookup_s": physical_time, "padding_s": padding,
            "external_s": road_time, "internal_s": internal_time, "insertion_s": insertion,
            "gross_wh": sum(max(value, 0) for value in samples)/self.units,
            "regen_wh": -sum(min(value, 0) for value in samples)/self.units,
            "net_wh": total/self.units, "peak_wh": peak/self.units,
            "threshold_wh": None if threshold is None else threshold/self.units,
            "min_wh": minimum, "final_wh": final, "coverage": dict(tiers), "path_trace": route_trace,
            "quantization_bound_wh": len(samples)*.5/self.units if energy != "reset" else len(samples)*.5,
        }


def snap(duration, grid):
    if grid == 0:
        return duration
    return max(grid, math.ceil(duration/grid)*grid)
