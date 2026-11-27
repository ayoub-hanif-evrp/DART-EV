"""Guard Stage 4 holdout release when legacy Gate C failed."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dart_ev.paths import project_root


class HoldoutReleaseBlockedError(RuntimeError):
    pass


def _load_gate_c_status() -> dict[str, Any]:
    root = project_root()
    gates_path = root / "results" / "stage4" / "decision_gates.json"
    dev_path = root / "reports" / "stage4" / "DEVELOPMENT_RESULTS.json"
    for path in (gates_path, dev_path):
        if path.is_file():
            doc = json.loads(path.read_text(encoding="utf-8"))
            gc = doc.get("gate_C")
            if isinstance(gc, dict):
                return {
                    "passed": bool(gc.get("passed", False)),
                    "pair_coverage": gc.get("pair_coverage"),
                    "median_B1_minus_B3_fixed_pair_s": gc.get("median_B1_minus_B3_fixed_pair_s"),
                    "source": str(path.relative_to(root)).replace("\\", "/"),
                }
    return {"passed": False, "source": "missing", "reason": "no_gate_artifact"}


def holdout_release_allowed(*, override: bool = False) -> tuple[bool, dict[str, Any]]:
    """Return whether holdouts may be unsealed under frozen legacy protocol."""
    if override:
        return True, {"override": True}
    gc = _load_gate_c_status()
    allowed = bool(gc.get("passed"))
    detail = {
        "gate_C": gc,
        "legacy_holdout_status": "LOCKED_after_gate_C_fail" if not allowed else "eligible",
        "policy": "Do not unseal temporal/spatial holdouts when Gate C failed.",
    }
    return allowed, detail


def assert_holdout_release_allowed(*, override: bool = False) -> dict[str, Any]:
    allowed, detail = holdout_release_allowed(override=override)
    if not allowed:
        raise HoldoutReleaseBlockedError(
            f"Holdout unseal blocked: Gate C passed={detail['gate_C'].get('passed')} "
            f"(source={detail['gate_C'].get('source')}). "
            "Corrected historical audit does not authorize release."
        )
    return detail