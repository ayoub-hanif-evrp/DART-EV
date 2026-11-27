"""Isolated clean-clone / import smoke checks for Stage 4 reproducibility."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json


def run_clean_check() -> dict:
    root = project_root()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src") + os.pathsep + env.get("PYTHONPATH", "")
    out: dict = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "executable": sys.executable,
        "checks": {},
    }

    cfg = (root / "configs" / "stage4.yaml").read_text(encoding="utf-8")
    out["checks"]["stage4_yaml_no_onedrive_path"] = "OneDrive" not in cfg and "C:\\Users" not in cfg

    proc = subprocess.run(
        [sys.executable, "-c", "import dart_ev; from dart_ev.stage4.replay import sequential_replay; print('ok')"],
        cwd=str(root),
        capture_output=True,
        text=True,
        env=env,
    )
    out["checks"]["import_dart_ev"] = proc.returncode == 0 and "ok" in (proc.stdout or "")
    out["checks"]["import_stderr_tail"] = (proc.stderr or "")[-500:]

    proc2 = subprocess.run(
        [sys.executable, "-m", "dart_ev.cli", "stage4", "--help"],
        cwd=str(root),
        capture_output=True,
        text=True,
        env=env,
    )
    out["checks"]["cli_stage4_help"] = proc2.returncode == 0 and "freeze" in (proc2.stdout or "")

    required = [
        "results/stage4/freeze.json",
        "results/stage4/development_summary.json",
        "reports/PROMPT_04_HANDOFF.md",
        "configs/stage4.yaml",
    ]
    out["checks"]["required_relative_artifacts"] = {p: (root / p).is_file() for p in required}
    out["status"] = (
        "ok"
        if all(
            [
                out["checks"]["stage4_yaml_no_onedrive_path"],
                out["checks"]["import_dart_ev"],
                out["checks"]["cli_stage4_help"],
                all(out["checks"]["required_relative_artifacts"].values()),
            ]
        )
        else "partial"
    )
    atomic_write_json(root / "results" / "stage4" / "clean_check.json", out)
    print(json.dumps(out, indent=2))
    return out
