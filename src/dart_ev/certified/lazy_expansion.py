"""Materialized subgraph H and expansion bookkeeping (STEP 06)."""

from __future__ import annotations

from dataclasses import dataclass, field

from dart_ev.certified.reference_model import FineSuccessor, GraphReferenceModel


@dataclass
class ExpandedRow:
    terminals: frozenset
    successors: tuple[FineSuccessor, ...]


@dataclass
class MaterializedSubgraph:
    """Expanded rows + frontier of reached but unexpanded states."""

    model: GraphReferenceModel
    source: int
    expanded: dict = field(default_factory=dict)
    frontier: set = field(default_factory=set)
    reached: set = field(default_factory=set)
    generated_movements: int = 0

    def __post_init__(self):
        self.source = int(self.source)
        self.reached.add(self.source)
        self.frontier.add(self.source)

    @property
    def n_expanded(self):
        return len(self.expanded)

    @property
    def n_frontier(self):
        return len(self.frontier)

    def expand(self, state):
        """Move ``state`` from frontier to expanded; discover all legal successors."""
        state = int(state)
        if state in self.expanded:
            return False
        if state not in self.frontier and state not in self.reached:
            raise ValueError(f"cannot expand unreached state {state}")
        successors = tuple(self.model.successors(state))
        terminals = self.model.terminals(state)
        self.expanded[state] = ExpandedRow(terminals=terminals, successors=successors)
        self.generated_movements += len(successors)
        self.frontier.discard(state)
        for succ in successors:
            self.reached.add(succ.target)
            if succ.target not in self.expanded:
                self.frontier.add(succ.target)
        return True

    def pick_frontier(self):
        """Deterministic: earliest (layer, state_id)."""
        if not self.frontier:
            return None
        return min(self.frontier, key=lambda s: (self.model.layer(s), s))
