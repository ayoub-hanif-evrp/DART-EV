"""STEP 14R-H confirmatory-v2 protocol freeze helper.

Full panel execution is intentionally gated. Calling ``run_if_authorized``
without an explicit approval phrase raises and writes nothing under rows/.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "configs" / "confirmatory_campaign_v2.yaml"
CAMPAIGN_ROOT = ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2"
PROTOCOL_SHA_PATH = CAMPAIGN_ROOT / "protocol.sha256"

APPROVAL_PHRASES = (
    "Approve confirmatory-v2 execution",
    "Approve confirmatory-v2-amendment-01 execution",
)

_APPROVAL_RE = re.compile(
    r"^\s*Approve\s+confirmatory-v2(?:-amendment-01)?\s+execution\b",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(
    r"\b(do\s+not|don't|dont|never|not\s+authorize|defer|refuse|without\s+approv)\b",
    re.IGNORECASE,
)


def load_config(path=None):
    path = Path(path or DEFAULT_CONFIG)
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    cfg["_config_path"] = str(path)
    return cfg


def protocol_sha256(path=None) -> str:
    path = Path(path or DEFAULT_CONFIG)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_protocol_checksum(path=None) -> dict:
    """Deposit canonical YAML checksum (14R-H freeze artifact)."""
    path = Path(path or DEFAULT_CONFIG)
    digest = protocol_sha256(path)
    CAMPAIGN_ROOT.mkdir(parents=True, exist_ok=True)
    line = f"{digest}  {path.relative_to(ROOT).as_posix()}\n"
    PROTOCOL_SHA_PATH.write_text(line, encoding="utf-8")
    meta = {
        "campaign_id": "confirmatory-v2",
        "config": path.relative_to(ROOT).as_posix(),
        "sha256": digest,
        "bytes": path.stat().st_size,
        "status": "PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH",
        "execution": "NOT_AUTHORIZED",
    }
    (CAMPAIGN_ROOT / "STATUS.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8",
    )
    return meta


def verify_protocol_checksum(path=None) -> bool:
    path = Path(path or DEFAULT_CONFIG)
    if not PROTOCOL_SHA_PATH.is_file():
        return False
    recorded = PROTOCOL_SHA_PATH.read_text(encoding="utf-8").split()[0]
    return recorded == protocol_sha256(path)


def approval_is_valid(phrase: str | None) -> bool:
    """Affirmative approval only; reject negated / deferred embeddings (14R-H1)."""
    if not phrase:
        return False
    text = " ".join(str(phrase).strip().split())
    if _NEGATION_RE.search(text):
        return False
    return bool(_APPROVAL_RE.match(text))


def _approval_ok(phrase: str | None) -> bool:
    return approval_is_valid(phrase)


def run_if_authorized(config_path=None, *, approval_phrase=None):
    """Refuse unauthorized execution. Authorized path is a future explicit step."""
    cfg = load_config(config_path)
    if cfg.get("campaign_id") != "confirmatory-v2":
        raise ValueError("unexpected campaign_id")
    if cfg.get("status") != "PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH":
        raise RuntimeError(
            f"refusing launch: config status is {cfg.get('status')!r}; "
            "expected PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH or a documented amendment"
        )
    if not verify_protocol_checksum(cfg.get("_config_path")):
        raise RuntimeError(
            "protocol checksum missing or mismatched; re-freeze or amend before launch"
        )
    if not _approval_ok(approval_phrase):
        raise PermissionError(
            "confirmatory-v2 execution not authorized. "
            "See docs/research_v2/CAMPAIGN_APPROVAL_v2.md. "
            "Required phrase starts with: 'Approve confirmatory-v2 execution'."
        )
    raise RuntimeError(
        "approval phrase accepted, but panel execution is not enabled in this "
        "14R-H freeze commit. A follow-up authorized execution step must wire "
        "panels A–E before launch."
    )


if __name__ == "__main__":
    meta = write_protocol_checksum()
    print(json.dumps(meta, indent=2))
    try:
        run_if_authorized()
    except PermissionError as exc:
        print(f"refuse_ok: {exc}")
