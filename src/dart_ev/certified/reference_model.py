"""Pure fine successor / terminal interface over an existing Graph (STEP 06).

Successors are yielded on demand from the reference graph without constructing
Index / DemandDriven rows. For Graph-backed G*, arcs already exist; expansion
still discovers them lazily into the materialized subgraph H.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from dart_ev.incremental.energy import Inverse


@dataclass(frozen=True, slots=True)
class FineSuccessor:
    arc_id: int
    target: int
    samples: tuple[int, ...]
    inverse: Inverse


class GraphReferenceModel:
    """Reference model adapter: stable state IDs and revision from ``Graph``."""

    def __init__(self, graph):
        self.graph = graph
        self._site_inventory = frozenset(
            site for terminals in graph.terminals for site in terminals
        )

    @property
    def revision(self):
        return self.graph.revision

    @property
    def capacity_wh(self):
        return self.graph.grid.capacity_wh

    @property
    def reserve_wh(self):
        return self.graph.grid.reserve_wh

    @property
    def site_inventory(self):
        return self._site_inventory

    def n_states(self):
        return len(self.graph.states)

    def layer(self, state):
        return self.graph.states[int(state)][1]

    def location(self, state):
        return self.graph.states[int(state)][0]

    def successors(self, state):
        """Lazy exact successors — one FineSuccessor per legal outgoing arc."""
        state = int(state)
        for movement in self.graph.outgoing[state].values():
            arc = movement.arc
            yield FineSuccessor(arc.id, arc.target, arc.samples, movement.inverse)

    def terminals(self, state):
        """Eligible site IDs at ``state`` (empty if none)."""
        return frozenset(self.graph.terminals[int(state)])

    def digest(self):
        grid = self.graph.grid
        payload = {
            "revision": self.graph.revision,
            "grid": [
                grid.start_s, grid.deadline_s, grid.step_s,
                grid.capacity_wh, grid.reserve_wh,
            ],
            "n_states": len(self.graph.states),
            "n_arcs": len(self.graph.arcs),
            "sites": sorted(self._site_inventory),
        }
        blob = json.dumps(payload, separators=(",", ":"))
        return hashlib.sha256(blob.encode()).hexdigest()
