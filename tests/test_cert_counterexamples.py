"""STEP 06 guards for STEP 05 counterexample catalogue (selected cases)."""

from dart_ev.certified import CertifiedRequest, SolveMode, solve
from dart_ev.incremental import Arc, Graph, Grid
from dart_ev.incremental.energy import reverse_steps
from dart_ev.incremental.reference import full_direct


def test_c2_net_energy_not_feasible():
    """Net-zero samples can still be reserve-infeasible (Prop. 1 / C2)."""
    grid = Grid(0, 1, 1, 9, 3)
    states = [("a", 0), ("b", 1)]
    arcs = [Arc(0, 0, 1, (7, -7))]
    terminals = [(1, 1)]
    graph = Graph(grid, states, arcs, terminals)
    assert reverse_steps((7, -7), 3, 9, 3) is None
    assert full_direct(graph)[0] == {}
    result = solve(graph, CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT))
    assert result.ranks[0].lower is None and result.ranks[0].upper is None
    assert result.status == "INSUFFICIENT_SITES"


def test_c8_resource_limit_not_unreachable():
    grid = Grid(0, 2, 1, 20, 2)
    states = [("o", 0), ("m", 1), ("t", 2)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 1, 2, (4,))]
    terminals = [(2, 7)]
    graph = Graph(grid, states, arcs, terminals)
    result = solve(
        graph,
        CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT, max_expansions=1),
    )
    assert result.status == "RESOURCE_LIMIT"
    assert result.status != "CERTIFIED_UNREACHABLE"
