"""Rebuild compact Stage 8 analysis and exact plotted assets from a clean checkout."""

from __future__ import annotations

import os
import subprocess
import sys
from uuid import uuid4

from dart_ev.stage7.common import read, require, save, sha
from dart_ev.stage8.inputs import OUT, ROOT


def main():
    destination = ROOT / "tmp" / f"stage8-clean-{uuid4().hex[:10]}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ | {
        "DART_EV_ROOT": str(destination),
        "PYTHONPATH": str(destination / "src"),
        "PYTHONUTF8": "1",
    }
    runs = []

    def run(argv, cwd, environment=None):
        result = subprocess.run(
            argv,
            cwd=cwd,
            env=environment,
            capture_output=True,
            encoding="utf-8",
            text=True,
            check=False,
        )
        require(
            result.returncode == 0,
            f"reproduction failed: {argv}\n{result.stdout}\n{result.stderr}",
        )
        runs.append(
            {"argv": argv, "stdout": result.stdout, "returncode": result.returncode}
        )
        return result.stdout.strip()

    branch = run(["git", "branch", "--show-current"], ROOT)
    revision = run(["git", "rev-parse", "HEAD"], ROOT)
    run(
        [
            "git",
            "clone",
            "--quiet",
            "--shared",
            "--single-branch",
            "--no-tags",
            "--no-checkout",
            "--branch",
            branch,
            "--config",
            "core.autocrlf=false",
            "--config",
            "core.eol=lf",
            str(ROOT),
            str(destination),
        ],
        ROOT,
    )
    run(
        [
            "git",
            "sparse-checkout",
            "set",
            "--cone",
            "src",
            "scripts",
            "tests",
            "prompts",
            "configs",
            "results/stage7",
            "results/stage8",
            "reports/stage7",
            "reports/stage8",
        ],
        destination,
    )
    run(["git", "checkout", "--quiet", revision], destination)
    require(
        not run(["git", "status", "--short"], destination),
        "checkout starts with local changes",
    )
    result = destination / "results/stage8"
    figure_ids = read(result / "figures/hashes.json")
    names = [
        "analysis.json",
        "retro_decisions.json",
        "critical_soc.json",
        "stage7_recomputed.json",
        "audit_statistics.json",
    ]
    files = [result / name for name in names]
    files.extend(
        p
        for folder in ("figure_data", "tables")
        for p in sorted((result / folder).glob("*"))
        if p.is_file() and not p.name.startswith("T06_")
    )
    checks = {p.relative_to(destination).as_posix(): sha(p) for p in files} | figure_ids
    commands = (
        ("stage8_run.py", "retrospect"),
        ("stage8_run.py", "analyze"),
        ("stage8_audit.py", "--compact-only"),
        ("stage8_check_statistics.py",),
        ("stage8_tables.py",),
        ("stage8_figures.py",),
    )
    for command, *args in commands:
        run([sys.executable, f"scripts/{command}", *args], destination, env)
    require(
        all(sha(destination / name) == value for name, value in checks.items()),
        "regenerated file differs",
    )
    require(
        read(result / "figures/hashes.json") == figure_ids,
        "regenerated figure index differs",
    )
    save(
        OUT / "reproduction.json",
        {
            "status": "PASS",
            "files": len(checks),
            "tested_commit": revision,
            "clean_checkout": str(destination),
            "compact_audit": read(result / "audit-compact.json"),
            "commands": runs,
        },
    )
    print("Verified", len(checks), "regenerated compact and plotted files", flush=True)


if __name__ == "__main__":
    main()
