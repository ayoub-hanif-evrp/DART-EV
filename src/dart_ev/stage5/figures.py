"""Stage 5 publication figures (stub until primary outcomes exist)."""
from __future__ import annotations

import json
from pathlib import Path

from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json


def generate_stage5_figures(*, force: bool = False) -> dict:
    root = project_root()
    fig_dir = root / "results" / "stage5" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    primary = root / "results" / "stage5" / "primary_test" / "probe_results.csv"
    status = "blocked"
    reason = "primary_test probe outcomes not present"
    if primary.is_file():
        status = "pending"
        reason = "figure scripts not yet wired; CSV source available"
    manifest = {"status": status, "reason": reason, "output_dir": str(fig_dir.relative_to(root))}
    atomic_write_json(fig_dir / "figure_manifest.json", manifest)
    return manifest