"""Pure fine successor / terminal interface over an existing Graph (STEP 06).

Successors are yielded on demand from the reference graph without constructing
Index / DemandDriven rows. For Graph-backed G*, arcs already exist; expansion
still discovers them lazily into the materialized subgraph H.
"""

from __future__ import annotations

from dataclasses import dataclass

from dart_ev.certified.identity import compute_model_digest
from dart_ev.incremental.energy import Inverse


@dataclass(frozen=True, slots=True)
class FineSuccessor:
    arc_id: int
    target: int
    samples: tuple[int, ...]
    inverse: Inverse


class GraphReferenceModel:
    """Reference model adapter: stable state IDs and revision from ``Graph``."""

    states_complete = True  # n_states() enumerates the full fine reference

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

    def physical_key(self, state):
        """Portable (location, layer) identity (stable on explicit graphs)."""
        loc, layer = self.graph.states[int(state)]
        return (loc, layer)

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
        """Topology-inclusive digest (identity schema v2)."""
        return compute_model_digest(self.graph)
