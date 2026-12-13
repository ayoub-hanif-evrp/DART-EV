"""STEP 14A: confirmatory protocol config loads; execution not silently enabled."""

from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "configs" / "confirmatory_campaign_v1.yaml"


def test_confirmatory_protocol_frozen_awaiting_auth():
    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    assert cfg["campaign_id"] == "confirmatory-v1"
    assert cfg["status"] == "PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH"
    assert cfg["g2_context"] == "ITERATE"
    assert cfg["g3g4_context"] == "ITERATE"
    assert cfg["substep_11B"] == "NOT_AUTHORIZED"
    assert cfg["resource_budget"]["downloads_allowed"] is False
    assert "mandatory_10x_speedup" in cfg["forbidden_success_conditions"]
    panels = cfg["panels"]
    assert panels["A_correctness"]["enabled"] is True
    assert panels["E_external_synthetic"]["network_id"] == "synthetic_external_v1"
    assert panels["F_casablanca"]["no_download"] is True
    assert panels["F_casablanca"]["skip_if_missing"] is True
    # Known-charge mode must have numeric battery_frac (no YAML typos).
    modes = panels["B_static_characterization"]["modes"]
    kc = next(m for m in modes if m["mode"] == "known_charge")
    assert isinstance(kc["battery_frac"], (int, float))


def test_confirmatory_approval_and_status_artifacts_exist():
    assert (ROOT / "docs" / "research_v2" / "CAMPAIGN_PROTOCOL_v1.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "CAMPAIGN_APPROVAL.md").is_file()
    status = ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v1" / "STATUS.md"
    assert status.is_file()
    text = status.read_text(encoding="utf-8")
    assert "NOT_AUTHORIZED" in text
    # No premature results deposit.
    root = ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v1"
    assert not (root / "rows.jsonl").exists()
    assert not (root / "summary.json").exists()
