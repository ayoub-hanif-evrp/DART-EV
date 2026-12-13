"""STEP 09: static pilot config + smoke (full pilot is scripts/run_cert_static_pilot.py)."""

from pathlib import Path

from dart_ev.certified.static_pilot import load_pilot_config, make_synthetic_graph, run_pilot, summarize


ROOT = Path(__file__).resolve().parents[1]


def test_pilot_config_predeclared():
    cfg = load_pilot_config()
    assert cfg["schema"] == 1
    assert cfg["name"] == "cert-static-pilot-v1"
    assert cfg["panels"]["synthetic"]["seeds"]
    assert "cert-baseline" in cfg["panels"]["synthetic"]["methods"]


def test_synthetic_graph_deterministic():
    g1 = make_synthetic_graph(
        9001, layers_choices=[3], width_choices=[2],
        capacity_choices=[16], reserve_max=2,
    )
    g2 = make_synthetic_graph(
        9001, layers_choices=[3], width_choices=[2],
        capacity_choices=[16], reserve_max=2,
    )
    assert len(g1.states) == len(g2.states)
    assert len(g1.arcs) == len(g2.arcs)


def test_pilot_outputs_exist_after_full_run():
    # Full pilot already executed in Step 09; assert artifacts present.
    out = ROOT / "results" / "v2" / "static_pilot"
    assert (out / "rows.json").is_file()
    assert (out / "summary.json").is_file()
    assert (out / "REPORT.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "G2_DECISION.md").is_file()
    text = (ROOT / "docs" / "research_v2" / "G2_DECISION.md").read_text(encoding="utf-8")
    assert "Decision:" in text
    assert "Validity:" in text
