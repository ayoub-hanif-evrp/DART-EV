"""Stage 5 measurement validation gates (read frozen config keys)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json


def load_stage5_config() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage5.yaml").read_text(encoding="utf-8"))


def compute_gates_v5(*, force: bool = False) -> dict[str, Any]:
    root = project_root()
    out = root / "results" / "stage5" / "gates_v5_summary.json"
    if out.is_file() and not force:
        return json.loads(out.read_text(encoding="utf-8"))

    cfg = load_stage5_config()
    gates = dict(cfg.get("gates_v5", {}))
    phase_dir = root / "results" / "stage5" / "primary_test"
    probe_csv = phase_dir / "probe_results.csv"

    summary: dict[str, Any] = {
        "status": "pending_outcomes",
        "gates_config": gates,
        "note": "Gates require primary_test probe outcomes; not computed until campaign completes.",
    }
    if probe_csv.is_file():
        summary["status"] = "placeholder"
        summary["probe_results_present"] = True
        summary["note"] = "Full gate evaluation not yet implemented; artifacts present."

    atomic_write_json(out, summary)
    report = root / "reports" / "stage5" / "GATES_V5.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(report, summary)
    return summary