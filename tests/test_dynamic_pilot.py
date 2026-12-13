"""STEP 11: dynamic pilot config + artifact smoke."""

from pathlib import Path

from dart_ev.certified.dynamic_pilot import load_config


ROOT = Path(__file__).resolve().parents[1]


def test_dynamic_pilot_config_predeclared():
    cfg = load_config()
    assert cfg["schema"] == 1
    assert cfg["name"] == "cert-dynamic-pilot-v1"
    assert "cert-dynamic" in cfg["panels"]["synthetic_nonrepeating"]["methods"]
    assert cfg.get("g2_context") == "ITERATE"


def test_dynamic_pilot_artifacts_present():
    out = ROOT / "results" / "v2" / "dynamic_pilot"
    assert (out / "rows.json").is_file()
    assert (out / "summary.json").is_file()
    assert (out / "REPORT.md").is_file()
    text = (ROOT / "docs" / "research_v2" / "G3G4_DECISION.md").read_text(encoding="utf-8")
    assert "Decision:" in text
    assert "11B" in text
