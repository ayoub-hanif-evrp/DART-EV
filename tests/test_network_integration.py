"""STEP 13: second-network descriptor + multi-network oracle smoke."""

from pathlib import Path

from dart_ev.networks import (
    SYNTHETIC_EXTERNAL_ID,
    build_synthetic_external_graph,
    run_network_oracle_smoke,
)
from dart_ev.networks.synthetic_external import load_synthetic_external_descriptor


ROOT = Path(__file__).resolve().parents[1]


def test_synthetic_external_descriptor_frozen():
    data = load_synthetic_external_descriptor()
    assert data["network_id"] == SYNTHETIC_EXTERNAL_ID
    assert data["class"] == "SYNTHETIC_STRESS"
    assert data["n_physical_sites"] == 3
    assert data["not_a_city"] is True


def test_synthetic_external_graph_builds():
    graph, meta = build_synthetic_external_graph()
    sites = set().union(*graph.terminals)
    assert len(sites) == meta["n_physical_sites"]
    assert len(graph.states) == len(meta["states"])


def test_network_oracle_smoke_pass():
    result = run_network_oracle_smoke()
    assert result["status"] == "PASS"
    assert result["intas_status"] == "PENDING_USER_DOWNLOAD_AUTH"
    assert result["third_network"]["selected"].startswith("MoST")
    names = {row["network"] for row in result["networks"]}
    assert "demo_fixture" in names
    assert SYNTHETIC_EXTERNAL_ID in names


def test_network_integration_artifacts_if_present():
    summary = ROOT / "results" / "v2" / "network_integration" / "summary.json"
    if not summary.exists():
        return
    import json
    data = json.loads(summary.read_text(encoding="utf-8"))
    assert data["status"] == "PASS"
    assert data["second_network"]["network_id"] == SYNTHETIC_EXTERNAL_ID
