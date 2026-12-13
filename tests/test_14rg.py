"""STEP 14R-G revised pilot smoke tests."""

from __future__ import annotations

from pathlib import Path

from dart_ev.certified.revised_pilot import CERT_METHOD_SPECS, load_config, run_pilot
from dart_ev.certified.timing_contract import conventional_median


ROOT = Path(__file__).resolve().parents[1]


def test_protocol_and_config_frozen():
    assert (ROOT / "docs" / "research_v2" / "PILOT_PROTOCOL_v2.md").is_file()
    cfg = load_config()
    assert cfg["name"] == "cert-revised-pilot-v2"
    assert cfg["timing_contract"] == "dart-ev-timing-v2"
    assert cfg["conventional_median"] is True
    assert "A_tiny_correctness" in cfg["panels"]
    assert "C_dynamic_lifecycle" in cfg["panels"]


def test_cert_method_specs_cover_config():
    cfg = load_config()
    needed = set()
    for panel in cfg["panels"].values():
        if not isinstance(panel, dict):
            continue
        for m in panel.get("methods") or []:
            if m.startswith("cert-") and m not in {"cert-static", "cert-dynamic"}:
                needed.add(m)
    assert needed <= set(CERT_METHOD_SPECS)


def test_conventional_median_even():
    assert conventional_median([1.0, 3.0, 2.0, 4.0]) == 2.5


def test_revised_pilot_runs_and_deposits(tmp_path=None):
    # Full bounded pilot; writes under results/v2/revised_pilot/
    result = run_pilot()
    assert result["n_rows"] > 0
    out = Path(result["out_dir"])
    assert (out / "rows.json").is_file()
    assert (out / "summary.json").is_file()
    assert (out / "REPORT.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "G2_DECISION_v2.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "G3G4_DECISION_v2.md").is_file()
    g2 = result["summary"]["g2"]["decision"]
    g34 = result["summary"]["g3g4"]["decision"]
    assert g2 in {"GO_CONDITIONAL", "ITERATE", "NO_GO", "NO_GO_NARROW"}
    assert g34 in {"GO_CONDITIONAL", "ITERATE", "NO_GO", "NO_GO_NARROW"}
    assert result["summary"]["g2"]["validity_mandatory"] == "PASS"
    assert result["summary"]["g3g4"]["validity_mandatory"] == "PASS"
