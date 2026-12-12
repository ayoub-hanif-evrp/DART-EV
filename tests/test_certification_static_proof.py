"""STEP 05 Gate G1: proof draft presence and required sections."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROOF = ROOT / "proofs" / "certification_static.md"

REQUIRED = (
    "dart-ev-cert-static-proof-v1",
    "Assumptions",
    "Proposition O1",
    "Proposition F1",
    "Proposition R1",
    "Theorem T1",
    "C1 —",
    "C9 —",
    "Proof → test traceability",
    "G1 decision:",
    "PASS",
)


def test_static_proof_draft_complete():
    text = PROOF.read_text(encoding="utf-8")
    missing = [marker for marker in REQUIRED if marker not in text]
    assert not missing, missing
    assert "coarse" in text.lower()
    assert "RESOURCE_LIMIT" in text
