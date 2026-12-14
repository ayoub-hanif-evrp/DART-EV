"""Development-only U2 retest after snapshot digest memo fix (Phase 2 preflight)."""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.flagship.lifecycle_pilot import run_strong_baseline_long_revision

OUT = Path(__file__).resolve().parents[3] / "results" / "flagship" / "diagnostics"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for rep in range(2):
        print(f"U2 retest rep={rep}", flush=True)
        row = run_strong_baseline_long_revision(
            workload_id="preflight_U2_snapshot_fix",
            pattern="alternate_restriction_U2",
            revisions=100,
            repeat=rep,
            snapshot_budget=32,
        )
        rows.append(row)
        snap = row.get("snapshot_costs", {})
        life = row.get("lifecycle_total_ms", {})
        print(
            "  life", life,
            "snap digest_ms", snap.get("digest_ms"),
            "hits/misses", snap.get("hits"), snap.get("misses"),
            flush=True,
        )
    (OUT / "u2_snapshot_retest.json").write_text(
        json.dumps({"rows": rows, "development_only": True}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "status": "ok",
        "lifecycles": [r["lifecycle_total_ms"] for r in rows if r.get("status") == "ok"],
        "snapshot_costs": [r.get("snapshot_costs") for r in rows if r.get("status") == "ok"],
    }, indent=2))


if __name__ == "__main__":
    main()
