"""Pytest fixtures for synthetic and integration tests."""
from __future__ import annotations

import networkx as nx
import pytest

from dart_ev.network.graph import EdgeMeta, NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel


@pytest.fixture
def tiny_graph() -> NetworkGraph:
    """Adversarial tiny graph: shortest path may be energy-infeasible with reserve."""
    g = nx.DiGraph()
    edges = {
        "e1": EdgeMeta("e1", 1000, 10, 100, "n1", "n2", [(0, 0), (1000, 0)]),
        "e2": EdgeMeta("e2", 100, 10, 10, "n2", "n3", [(1000, 0), (1100, 0)]),
        "e3": EdgeMeta("e3", 2000, 50, 40, "n1", "n4", [(0, 0), (0, 2000)]),
        "e4": EdgeMeta("e4", 100, 50, 2, "n4", "n3", [(0, 2000), (100, 2000)]),
    }
    for eid, meta in edges.items():
        g.add_node(eid, length=meta.length_m)
    g.add_edge("e1", "e2")
    g.add_edge("e3", "e4")
    bbox = (0, 0, 1100, 2000)
    return NetworkGraph(net_path=__file__, nx_digraph=g, edges=edges, bbox=bbox)


@pytest.fixture
def tiny_cost_model(tiny_graph) -> EdgeCostModel:
    bins = {
        0: {
            "e1": {"traveltime": 120.0, "sampledSeconds": 100.0},
            "e2": {"traveltime": 15.0, "sampledSeconds": 50.0},
            "e3": {"traveltime": 500.0, "sampledSeconds": 80.0},
            "e4": {"traveltime": 12.0, "sampledSeconds": 40.0},
        },
        900: {
            "e1": {"traveltime": 200.0, "sampledSeconds": 90.0},
        },
    }
    return EdgeCostModel(tiny_graph, scenario_bins=bins)