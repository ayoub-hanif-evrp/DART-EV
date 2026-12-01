"""Causal traffic profiles and a transparent signed mechanical energy model."""

from collections import defaultdict
import math

from .graph import Arc, Batch, Graph, Grid
from .schema import digest


def energy_samples(segments, vehicle, *, entry_speed, exit_speed):
    """Free rolling/aero work and prescribed kinetic changes as signed Wh samples.

    Segments are (actual moving metres, average speed m/s, elapsed seconds).
    Entry/exit speed fixes the state boundary, independent of incoming SOC.
    """
    mass = vehicle["mass_kg"]
    inertia = mass + vehicle["rotating_mass_kg"]
    propulsion, recuperation = vehicle["propulsion_efficiency"], vehicle["recuperation_efficiency"]
    rolling = mass * 9.80665 * vehicle["rolling_coefficient"]
    aero = 0.5 * 1.225 * vehicle["drag_coefficient"] * vehicle["resistance_area_m2"]
    samples = []
    previous = entry_speed
    for metres, speed, seconds in segments:
        kinetic = 0.5 * inertia * (speed**2 - previous**2)
        samples.append((kinetic / propulsion if kinetic >= 0 else kinetic * recuperation) / 3600)
        samples.append(((rolling + aero * speed**2) * metres / propulsion +
                        vehicle["auxiliary_w"] * seconds) / 3600)
        previous = speed
    end = 0.5 * inertia * (exit_speed**2 - previous**2)
    samples.append((end / propulsion if end >= 0 else end * recuperation) / 3600)
    return tuple(math.floor(value + 0.5) for value in samples)


def mean_history(measurements):
    result = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    for observed in measurements:
        for edge, bins in observed["entry_profiles"].items():
            for time, (count, total) in bins.items():
                row = result[edge][int(time)]
                row[0] += count
                row[1] += total
    return {edge: dict(bins) for edge, bins in result.items()}


def traffic_time(edge, clock, issue, history, current, geometry, event, config):
    metres, speed = geometry["length_m"], geometry["speed_mps"]
    period, minimum = config["history_bin_s"], config["minimum_traversals"]
    bin_id = clock // period * period + period // 2
    support, total = history.get(edge, {}).get(bin_id, (0, 0))
    free = metres / speed
    duration = max(free, total / support) if support >= minimum else free
    label = "historical" if support >= minimum else "free_flow"
    observed_count, observed_total = current.get(edge, (0, 0))
    if observed_count >= minimum and 0 <= clock - issue < config["current_horizon_s"]:
        duration = 0.5 * (duration + max(free, observed_total / observed_count))
        label += "+current"
    if event and edge in event["edges"] and event["on"] <= clock < event["off"]:
        duration = max(duration, metres / event["speed"])
        label += "+restriction"
    return duration, label


def _make_movements(topology):
    origins = topology["origins"]
    by_edge = defaultdict(list)
    for site, record in enumerate(topology["sites"]):
        by_edge[record["edge"]].append((f"site:{site}", record))
    moves = []
    for (source, target), connection in sorted(topology["turns"].items()):
        moves.append((source, target, source, connection, None))
    for edge, options in sorted(by_edge.items()):
        for target, record in options:
            moves.append((edge, target, edge, (), record["arrival_pos_m"]))
    for source, target, edge, connector, endpoint in list(moves):
        if source in origins:
            moves.append((f"start:{source}", target, edge, connector, endpoint))
    return moves


class CostField:
    """Stable time expansion and causal forecasts sharing an absolute deadline."""

    def __init__(self, topology, app, vehicle):
        self.topology = topology
        self.app = app
        self.vehicle = vehicle
        self.moves = _make_movements(topology)
        self.grid = Grid(app["issues_s"][0], app["deadline_s"], app["grid_s"],
                         int(vehicle["capacity_wh"]), app["reserve_wh"])
        self.last_layer = (self.grid.deadline_s - self.grid.start_s) // self.grid.step_s
        self.locations = sorted(topology["roads"]) + [f"site:{i}" for i in range(len(topology["sites"]))]
        self.locations += [f"start:{edge}" for edge in sorted(topology["origins"])]
        self.lookup = {name: i for i, name in enumerate(self.locations)}
        self.states = [(place, t) for t in range(self.last_layer + 1) for place in self.locations]
        self.terminals = [(self.state(f"site:{site}", t), site)
                          for t in range(self.last_layer + 1) for site in range(len(topology["sites"]))]

    def state(self, location, layer):
        return len(self.locations) * layer + self.lookup[location]

    def issue(self, issue, history, current, event, previous=None, receipt=None):
        """Leave expired transitions untouched and replace the rest."""
        start = (issue - self.grid.start_s) // self.grid.step_s
        status = defaultdict(int)
        arcs = {} if previous is None else {
            key: value for key, value in previous.items() if key % self.last_layer < start
        }
        clocks = range(start, self.last_layer)
        traffic = {}
        for edge, geometry in self.topology["roads"].items():
            for layer in clocks:
                traffic[edge, layer] = traffic_time(edge, self.grid.time(layer), issue, history,
                                                    current, geometry, event, self.app)
        cost_rows = None if receipt is None else []
        boundary_speed = self.app["boundary_speed_mps"]
        for move_id, (source, target, edge, connector, endpoint) in enumerate(self.moves):
            length = self.topology["roads"][edge]["length_m"]
            actual_length = length if endpoint is None else endpoint
            entry = 0 if source.startswith("start:") else boundary_speed
            exit_speed = 0 if endpoint is not None else boundary_speed
            for layer in clocks:
                seconds, support = traffic[edge, layer]
                seconds *= actual_length / length
                sections = [(actual_length, actual_length / seconds, seconds), *connector]
                movement_seconds = sum(chunk[2] for chunk in sections)
                end = layer + max(1, math.ceil(movement_seconds / self.grid.step_s))
                if end <= self.last_layer:
                    arc_id = move_id * self.last_layer + layer
                    samples = energy_samples(sections, self.vehicle, entry_speed=entry, exit_speed=exit_speed)
                    arcs[arc_id] = Arc(arc_id, self.state(source, layer), self.state(target, end), samples)
                    status[support] += 1
                    if cost_rows is not None:
                        cost_rows.append([arc_id, round(movement_seconds, 9), support])
        if receipt is not None:
            receipt.update({"validated_fields": cost_rows, "status_counts": status, "issue_s": issue})
        return arcs, dict(status)

    def graph(self, arcs):
        return Graph(self.grid, self.states, arcs.values(), self.terminals)

    def physical_path(self, witness):
        return [self.moves[arc_id // self.last_layer][2] for arc_id in witness["arc_ids"]]

    def fingerprint(self, arcs):
        return digest([(i, arc.source, arc.target, arc.samples) for i, arc in sorted(arcs.items())])


def differences(before, after):
    return Batch(
        upsert=tuple(arc for key, arc in after.items() if before.get(key) != arc),
        delete=tuple(key for key in before if key not in after),
    )


def predicted_minimum(graph, witness, battery):
    charge, minimum = battery, battery
    for arc_id in witness["arc_ids"]:
        for demand in graph.arcs[arc_id].arc.samples:
            charge = min(graph.grid.capacity_wh, charge - demand)
            minimum = min(minimum, charge)
    return minimum
