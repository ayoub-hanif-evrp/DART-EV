#!/usr/bin/env python3
"""Regenerate Stage 5 figures into results/stage5/figures/ and paper/figures/."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from dart_ev.stage5.figures import generate_stage5_figures  # noqa: E402


def main() -> int:
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    print(json.dumps(generate_stage5_figures(force=args.force), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())