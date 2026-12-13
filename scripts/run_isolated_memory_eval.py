#!/usr/bin/env python3
"""STEP 12: isolated per-method memory evaluation."""

from __future__ import annotations

import json
import sys

from dart_ev.incremental.memory_eval import run_eval


def main():
    result = run_eval()
    print(json.dumps({
        "out_dir": result["out_dir"],
        "n_methods": result["summary"]["n_methods"],
        "findings": result["summary"]["findings"],
        "rss_delta_vs_graph_only": result["summary"]["rss_delta_vs_graph_only"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
