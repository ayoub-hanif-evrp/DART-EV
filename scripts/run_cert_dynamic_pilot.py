#!/usr/bin/env python3
"""Run the STEP 11 dynamic pilot (Gates G3/G4)."""

from __future__ import annotations

import argparse
import json
import sys

from dart_ev.certified.dynamic_pilot import run_pilot


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    args = parser.parse_args(argv)
    result = run_pilot(args.config)
    summary = result["summary"]
    print(json.dumps({
        "decision": summary["decision"],
        "validity": summary["validity_mandatory"],
        "n_rows": summary["n_rows"],
        "median_T_ms": summary["median_T_ms"],
        "out_dir": result["out_dir"],
        "casablanca": summary["casablanca"],
        "substep_11B": summary["substep_11B"],
    }, indent=2))
    return 0 if summary["validity_mandatory"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
