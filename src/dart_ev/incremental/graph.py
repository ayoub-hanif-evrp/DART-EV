"""Validated graph storage and transactional batches on a fixed time grid."""

from dataclasses import dataclass

from .energy import LIMIT, MAX_SAMPLES, Inverse, integer


@dataclass(frozen=True, slots=True)
class Grid:
    start_s: int
    deadline_s: int
    step_s: int
    capacity_wh: int
    reserve_wh: int

    def __post_init__(self):
        integer(self.start_s, "start_s")
        integer(self.deadline_s, "deadline_s", self.start_s)
        integer(self.step_s, "step_s", 1)
        integer(self.capacity_wh, "capacity_wh", 1)
        integer(self.reserve_wh, "reserve_wh", 0, self.capacity_wh)
        if (self.deadline_s - self.start_s) % self.step_s:
            raise ValueError("deadline_s must be on the time grid")

    def time(self, layer):
        return self.start_s + layer * self.step_s


@dataclass(frozen=True, slots=True)
class Arc:
    id: int
    source: int
    target: int
    samples: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Batch:
    """Upsert and delete arc IDs, and set site eligibility at individual states."""

    upsert: tuple[Arc, ...] = ()
    delete: tuple[int, ...] = ()
    terminals: tuple[tuple[int, int, bool], ...] = ()


@dataclass(frozen=True, slots=True)
class _Movement:
    arc: Arc
    inverse: Inverse


class Graph:
    """State IDs are stable row IDs. Parallel arcs have distinct stable IDs."""

    def __init__(self, grid, states, arcs=(), terminals=()):
        if not isinstance(grid, Grid):
            raise ValueError("expected a Grid")
        self.grid = grid
        keys = []
        for location, layer in states:
            if not isinstance(location, str) or not location:
                raise ValueError("location must be a nonempty string")
            integer(layer, "state layer", 0, (grid.deadline_s - grid.start_s) // grid.step_s)
            keys.append((location, layer))
        self.states = tuple(keys)
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate location/time state")
        self.order = tuple(sorted(range(len(keys)), key=lambda state: (keys[state][1], state), reverse=True))
        self.rank = [0] * len(keys)
        for rank, state in enumerate(self.order):
            self.rank[state] = rank
        self.arcs = {}
        self.outgoing = [{} for _ in keys]
        self.predecessors = [{} for _ in keys]
        self.terminals = [set() for _ in keys]
        self.revision = 0
        self.apply(Batch(tuple(arcs), (), tuple((x, s, True) for x, s in terminals)))

    def state(self, value):
        return integer(value, "state ID", 0, len(self.states) - 1)

    def _compile(self, arc):
        source, target = self.state(arc.source), self.state(arc.target)
        if self.states[source][1] >= self.states[target][1]:
            raise ValueError("each arc must strictly advance time")
        if not isinstance(arc.samples, tuple) or not 1 <= len(arc.samples) <= MAX_SAMPLES:
            raise ValueError("each arc must have a nonempty bounded tuple of energy samples")
        for demand in arc.samples:
            integer(demand, "energy demand", -LIMIT, LIMIT)
        return _Movement(arc, Inverse.compile(arc.samples, self.grid.capacity_wh, self.grid.reserve_wh))

    def _attach(self, movement):
        arc = movement.arc
        self.arcs[arc.id] = self.outgoing[arc.source][arc.id] = movement
        sources = self.predecessors[arc.target]
        sources[arc.source] = sources.get(arc.source, 0) + 1

    def _detach(self, movement):
        arc = movement.arc
        del self.arcs[arc.id], self.outgoing[arc.source][arc.id]
        sources = self.predecessors[arc.target]
        if sources[arc.source] == 1:
            del sources[arc.source]
        else:
            sources[arc.source] -= 1

    def apply(self, batch):
        """Validate all edits before mutation. Return sources, arc count, terminal count."""
        if not isinstance(batch, Batch):
            raise ValueError("expected a Batch")
        seen_arcs = set()
        replacements = []
        terminal_changes = []
        for raw_id in batch.delete:
            arc_id = integer(raw_id, "arc ID")
            if arc_id in seen_arcs or arc_id not in self.arcs:
                raise ValueError(f"duplicate or missing deleted arc {arc_id}")
            seen_arcs.add(arc_id)
            replacements.append((self.arcs[arc_id], None))
        for arc in batch.upsert:
            if not isinstance(arc, Arc):
                raise ValueError("expected an Arc")
            arc_id = integer(arc.id, "arc ID")
            if arc_id in seen_arcs:
                raise ValueError(f"duplicate arc edit {arc_id}")
            seen_arcs.add(arc_id)
            # Validate even if Python equality could conflate a bool and an int.
            new = self._compile(arc)
            old = self.arcs.get(arc_id)
            if old != new:
                replacements.append((old, new))
        seen_terminals = set()
        for state, site, enabled in batch.terminals:
            pair = self.state(state), integer(site, "site ID")
            if type(enabled) is not bool or pair in seen_terminals:
                raise ValueError("terminal edits require a Boolean and unique state/site pairs")
            seen_terminals.add(pair)
            if (site in self.terminals[state]) != enabled:
                terminal_changes.append((state, site, enabled))

        dirty = set()
        for old, new in replacements:
            if old is not None:
                self._detach(old)
                dirty.add(old.arc.source)
            if new is not None:
                self._attach(new)
                dirty.add(new.arc.source)
        for state, site, enabled in terminal_changes:
            if enabled:
                self.terminals[state].add(site)
            else:
                self.terminals[state].remove(site)
            dirty.add(state)
        if dirty:
            self.revision += 1
        return dirty, len(replacements), len(terminal_changes)
