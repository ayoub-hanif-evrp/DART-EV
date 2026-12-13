"""STEP 14R-H confirmatory-v2 protocol freeze tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from dart_ev.certified.confirmatory_v2 import (
    load_config,
    protocol_sha256,
    run_if_authorized,
    verify_protocol_checksum,
    write_protocol_checksum,
)


ROOT = Path(__file__).resolve().parents[1]


def test_protocol_artifacts_exist():
    assert (ROOT / "configs" / "confirmatory_campaign_v2.yaml").is_file()
    assert (ROOT / "docs" / "research_v2" / "CAMPAIGN_PROTOCOL_v2.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "CAMPAIGN_APPROVAL_v2.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "CONFIRMATORY_V2_RUNNER.md").is_file()
    assert (ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2" / "STATUS.md").is_file()


def test_confirmatory_v1_untouched():
    v1 = ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v1" / "STATUS.md"
    assert v1.is_file()
    text = v1.read_text(encoding="utf-8")
    assert "NOT_AUTHORIZED" in text or "DEFERRED" in text or "not authorized" in text.lower()
    assert not (ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v1" / "rows.jsonl").exists()


def test_config_aligned_with_iterate_and_disjoint_seeds():
    cfg = load_config()
    assert cfg["campaign_id"] == "confirmatory-v2"
    assert cfg["status"] == "PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH"
    assert cfg["timing_contract"] == "dart-ev-timing-v2"
    assert cfg["g2_context"] == "ITERATE"
    assert cfg["g3g4_context"] == "ITERATE"
    assert cfg["parent_status"] == "DEFERRED_UNCHANGED"
    assert "mandatory_exact_speedup_over_demand" in cfg["forbidden_success_conditions"]
    # 15xxx block — disjoint from revised pilot 14xxx and confirmatory-v1 14xxx
    assert cfg["seeds"]["static_panel"][0] >= 15000
    assert cfg["panels"]["C_dynamic_lifecycle"]["origin_diversification"] == "implemented_required"


def test_checksum_deposit_and_refuse_launch():
    meta = write_protocol_checksum()
    assert meta["execution"] == "NOT_AUTHORIZED"
    assert verify_protocol_checksum()
    assert len(protocol_sha256()) == 64
    with pytest.raises(PermissionError):
        run_if_authorized()
    # Approval phrase alone still cannot execute panels in this freeze commit.
    with pytest.raises(RuntimeError, match="14R-H freeze"):
        run_if_authorized(approval_phrase="Approve confirmatory-v2 execution")


def test_no_rows_deposited():
    root = ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2"
    assert not (root / "rows.jsonl").exists()
    assert not (root / "summary.json").exists()
