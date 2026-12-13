#!/usr/bin/env python3
"""Run the STEP 09 static scalability pilot (Gate G2)."""

from __future__ import annotations

import argparse
import json
import sys

from dart_ev.certified.static_pilot import run_pilot


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default=None,
        help="Path to cert_static_pilot_v1.yaml (default: configs/cert_static_pilot_v1.yaml)",
    )
    args = parser.parse_args(argv)
    result = run_pilot(args.config)
    summary = result["summary"]
    print(json.dumps({
        "decision": summary["decision"],
        "validity": summary["validity_mandatory"],
        "n_rows": summary["n_rows"],
        "out_dir": result["out_dir"],
        "casablanca": summary["casablanca"],
    }, indent=2))
    return 0 if summary["validity_mandatory"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
