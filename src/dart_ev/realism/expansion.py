"""Exact sparse expansion for an explicit set of departure queries."""

from collections import defaultdict
from dataclasses import dataclass
import heapq
import math
from time import perf_counter_ns

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.schema import digest
from .models import snap


class IndexLimit(MemoryError):
    def __init__(self, states, arcs):
        super().__init__(f"expansion exceeded resource cap at {states} states / {arcs} arcs")
        self.states, self.arcs = states, arcs


@dataclass
class Expansion:
    """Source-reachable transitions and fixed request metadata."""

    grid: Grid
    states: set
    arcs: list
    terminals: list
    starts: dict


class Footprint:
    def __init__(self, topology):
        self.topology = topology
        self.stations = {row["edge"]: (site, row) for site, row in enumerate(topology["stations"])}
        self.moves = {}
        for edge in sorted(topology["roads"]):
            options = [(child, None) for child in sorted(topology["turns"].get(edge, {}))]
            if edge in self.stations:
                site, row = self.stations[edge]
                options.append((f"site:{site}", row["arrival_pos_m"]))
            self.moves[edge] = [(child, end, i) for i, (child, end) in enumerate(options)]
        names = sorted(topology["roads"]) + ["start:" + edge for edge in sorted(topology["origins"])]
        self.move_ids = {}
        for node in names:
            edge = node.removeprefix("start:")
            for child, _, _ in self.moves[edge]:
                self.move_ids[node, child] = len(self.move_ids)
        self.optimistic = self.minimum_times()

    def minimum_times(self):
        """Reverse lower bounds using zero turn delay and free-flow road speed."""
        reverse = defaultdict(list)
        search, dist = [], {}
        for edge, options in self.topology["turns"].items():
            length, speed, *_ = self.topology["roads"][edge]
            for child in options:
                reverse[child].append((edge, length/speed))
        for edge, (_, row) in self.stations.items():
            dist[edge] = row["arrival_pos_m"]/self.topology["roads"][edge][1]
            heapq.heappush(search, (dist[edge], edge))
        while search:
            distance, child = heapq.heappop(search)
            if distance != dist[child]:
                continue
            for node, cost in reverse[child]:
                value = distance + cost
                if value < dist.get(node, math.inf):
                    dist[node] = value
                    heapq.heappush(search, (value, node))
        return dist

    def expand(self, field, origins, budget, step, limits, traffic="recent", *, prune=True):
        """Keep every state and arc on every deadline-usable path from the requests."""
        grid = Grid(field.issue, field.issue + budget, step,
                    round(field.vehicle["capacity_wh"]*field.units),
                    int(field.config["reserve_wh"]*field.units))
        layers = budget // step
        starts = {edge: ("start:" + edge, 0) for edge in sorted(origins)}
        states = set(starts.values())
        queues = [list(starts.values()), *([] for _ in range(layers))]
        terminals, arcs = [], []
        for queue in queues:
            for node, layer in queue:
                edge = node.removeprefix("start:")
                time = grid.time(layer)
                if node.startswith("site:"):
                    terminals.append(((node, layer), int(node.split(":")[1])))
                    continue
                if layer == layers or (prune and self.optimistic.get(edge, math.inf) > budget - layer*step + 1e-9):
                    continue
                for child, terminal, _ in self.moves[edge]:
                    road, internal, wait, samples, _ = field.movement(
                        edge, child if terminal is None else None, time, traffic, "motion", terminal,
                        node.startswith("start:"),
                    )
                    after = layer + snap(road + internal + wait, step) // step
                    before = node, layer
                    end = child, after
                    if after > layers:
                        continue
                    if prune and terminal is None and self.optimistic.get(child, math.inf) > budget - after*step + 1e-9:
                        continue
                    physical_id = self.move_ids[node, child]
                    arc_id = physical_id * (layers + 1) + layer
                    arcs.append((arc_id, before, end, samples))
                    if end not in states:
                        states.add(end)
                        queues[after].append(end)
                    if len(states) > limits["max_index_states"] or len(arcs) > limits["max_index_arcs"]:
                        raise IndexLimit(len(states), len(arcs))
        return Expansion(grid, states, arcs, terminals, starts)


def compile_pair(left, right=None, *, graph_type=Graph):
    """Use a fixed union of two reachable universes for their prespecified patch."""
    if right is not None and (left.grid != right.grid or left.starts != right.starts):
        raise ValueError("repair requires the same deadline and departure states")
    union = left.states if right is None else left.states | right.states
    states = sorted(union, key=lambda state: (state[1], state[0]))
    enumerate_states = {name: i for i, name in enumerate(states)}

    def compile_one(spec):
        arcs = {i: Arc(i, enumerate_states[x], enumerate_states[y], samples) for i, x, y, samples in spec.arcs}
        terminals = {(enumerate_states[name], site) for name, site in spec.terminals}
        return arcs, terminals

    left_arcs, left_sites = compile_one(left)
    source = {name: enumerate_states[state] for name, state in left.starts.items()}
    graph = graph_type(left.grid, states, left_arcs.values(), left_sites)
    if right is None:
        return graph, source
    right_arcs, right_sites = compile_one(right)
    return graph, source, left_arcs, left_sites, right_arcs, right_sites


def patch_between(old_arcs, old_sites, new_arcs, new_sites):
    return Batch(tuple(arc for key, arc in new_arcs.items() if old_arcs.get(key) != arc),
                 tuple(key for key in old_arcs if key not in new_arcs),
                 tuple((*pair, False) for pair in sorted(old_sites - new_sites)) +
                 tuple((*pair, True) for pair in sorted(new_sites - old_sites)))


def signature(index, with_witness=True):
    return digest([sorted([item.site, item.need_wh, item.arc_id] if with_witness else item.need_wh
                          for item in index.labels(id_)) for id_ in range(len(index.graph.states))])


def physical_witness(index, state, site):
    witness = index.witness(state, site)
    return [index.graph.states[index.graph.arcs[arc_id].arc.source][0].removeprefix("start:")
            for arc_id in witness["arc_ids"]]


def queries(index, origins, units):
    result = []
    for name, state in sorted(origins.items()):
        labels = index.labels(state)
        result.append({"origin": name, "threshold_wh": [row.need_wh/units for row in labels],
                       "sites": [row.site for row in labels],
                       "paths": [physical_witness(index, state, row.site) for row in labels]})
    return result


def run_query(field, footprint, origins, budget, step, limits, traffic="recent"):
    start = perf_counter_ns()
    spec = footprint.expand(field, origins, budget, step, limits, traffic)
    after_costs = perf_counter_ns()
    graph, roots = compile_pair(spec)
    after_graph = perf_counter_ns()
    index = Index(graph, 2)
    after_index = perf_counter_ns()
    result = queries(index, roots, field.units)
    return result, {
        "cost_state_ms": (after_costs-start)/1e6, "graph_ms": (after_graph-after_costs)/1e6,
        "index_ms": (after_index-after_graph)/1e6, "query_ms": (perf_counter_ns()-after_index)/1e6,
        "states": len(graph.states), "arcs": len(graph.arcs), "labels": sum(map(len, index.rows)),
    }
