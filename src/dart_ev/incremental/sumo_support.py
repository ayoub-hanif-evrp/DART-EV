"""SUMO executable discovery and checked JSON for matched replay."""

import os
from pathlib import Path
from shutil import which
import sys

from .schema import canonical as serialize, checksum as sha, digest, read, write as save

PROBE = "dart-ev-validation-probe"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_sumo():
    executable = which("sumo")
    home = os.environ.get("SUMO_HOME")
    if home is not None:
        location = Path(home)
        path = location / "bin" / ("sumo.exe" if os.name == "nt" else "sumo")
        if path.is_file():
            executable = str(path)
    require(executable is not None, "SUMO executable unavailable; set SUMO_HOME or PATH")
    if home is not None:
        tools = str(Path(home) / "tools")
        if tools not in sys.path:
            sys.path.insert(0, tools)
    return Path(executable).resolve()
