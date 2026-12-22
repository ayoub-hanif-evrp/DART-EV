"""Supplementary snapshot-capacity panel on the frozen repeated-input controls."""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.flagship.validation_campaign import spawn_method_job

ROOT = Path(__file__).resolve().parents[3]
TRACES = ROOT / "configs" / "flagship" / "validation_v1" / "traces.json"
OUT = ROOT / "results" / "flagship" / "validation_v1" / "cache_sensitivity"


def run_cache_sensitivity() -> dict:
    design = json.loads(TRACES.read_text(encoding="utf-8"))
    controls = [t for t in design["traces"] if t["family"] == "repeated_input"]
    capacities = [8, 32, 128, 256]
    rows = []
    OUT.mkdir(parents=True, exist_ok=True)
    for trace in controls:
        for cap in capacities:
            job = {
                "method": "snapshot-cache",
                "trace": trace,
                "timing_repeat": 0,
                "measure_memory": True,
                "cache_entries": cap,
            }
            print("CACHE", trace["trace_id"], cap, flush=True)
            row = spawn_method_job(job)
            row["capacity"] = cap
            rows.append(row)
            print(" ", row.get("status"), row.get("lifecycle_ms"), row.get("snapshot_costs"), flush=True)
    payload = {
        "status": "OK" if all(r.get("status") == "ok" for r in rows) else "FAIL",
        "capacities": capacities,
        "unit": "source entries",
        "traces": [t["trace_id"] for t in controls],
        "note": "Sensitivity only. Primary estimates use the predeclared capacity of 32.",
        "rows": rows,
    }
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
