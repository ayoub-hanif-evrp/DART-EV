"""Project root and canonical path resolution."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


def _walk_up_for_marker(start: Path, marker: str = "pyproject.toml") -> Path | None:
    cur = start.resolve()
    for _ in range(12):
        if (cur / marker).is_file():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return None


@lru_cache(maxsize=1)
def project_root() -> Path:
    env = os.environ.get("DART_EV_ROOT")
    if env:
        p = Path(env).expanduser().resolve()
        if (p / "pyproject.toml").is_file():
            return p
    here = Path(__file__).resolve().parent
    found = _walk_up_for_marker(here)
    if found is not None:
        return found
    # src/dart_ev -> repo root is parents[2]
    candidate = here.parents[2]
    if (candidate / "pyproject.toml").is_file():
        return candidate
    return here.parents[2]


def config_path(name: str = "stage1.yaml") -> Path:
    return project_root() / "configs" / name


def datasets_dir() -> Path:
    return project_root() / "datasets"


def results_dir() -> Path:
    return project_root() / "results" / "stage1"


def reports_dir() -> Path:
    return project_root() / "reports"


def manifests_dir() -> Path:
    return datasets_dir() / "manifests"


def resolve_data_path(rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute():
        return p
    return project_root() / rel


def sumo_home() -> Path | None:
    raw = os.environ.get("SUMO_HOME")
    if not raw:
        default = Path(r"C:\Program Files (x86)\SUMO")
        if default.is_dir():
            return default
        return None
    return Path(raw).expanduser().resolve()


def sumo_binary(name: str = "sumo") -> Path | None:
    home = sumo_home()
    if home is None:
        return None
    exe = home / "bin" / f"{name}.exe" if os.name == "nt" else home / "bin" / name
    if exe.is_file():
        return exe
    return None