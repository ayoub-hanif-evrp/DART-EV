from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

import yaml

from dart_ev.paths import project_root, sumo_binary, sumo_home

ROOT = project_root()
OUTPUT = ROOT / "results/stage7"
RAW = OUTPUT / "raw"
CONFIG = ROOT / "configs/stage7.yaml"
PROBE = "s7-probe"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def configuration():
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def serialize(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(serialize(value)).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    temporary.write_bytes(serialize(value) + b"\n")
    temporary.replace(path)


def load_sumo():
    home = sumo_home()
    executable = sumo_binary()
    require(home is not None and executable is not None, "SUMO installation unavailable")
    tools = str(home / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    return executable
