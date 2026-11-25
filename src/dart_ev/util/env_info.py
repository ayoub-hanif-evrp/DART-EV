"""Environment and dependency metadata."""
from __future__ import annotations

import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from typing import Any

from dart_ev.paths import sumo_binary, sumo_home


def package_versions(names: list[str] | None = None) -> dict[str, str]:
    names = names or [
        "numpy",
        "scipy",
        "pandas",
        "networkx",
        "pyproj",
        "pyyaml",
        "pytest",
    ]
    out: dict[str, str] = {}
    for n in names:
        try:
            out[n] = metadata.version(n)
        except metadata.PackageNotFoundError:
            out[n] = "not installed"
    return out


def sumo_version() -> str | None:
    exe = sumo_binary("sumo")
    if exe is None:
        return None
    try:
        r = subprocess.run(
            [str(exe), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        line = (r.stdout or r.stderr or "").strip().splitlines()
        return line[0] if line else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def collect_env_info(git_commit: str | None = None) -> dict[str, Any]:
    return {
        "collected_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": sys.version,
        "packages": package_versions(),
        "sumo_home": str(sumo_home()) if sumo_home() else None,
        "sumo_version": sumo_version(),
        "git_commit": git_commit,
    }