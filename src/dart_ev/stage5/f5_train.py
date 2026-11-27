"""Build immutable F5 historical travel-time field from training seeds."""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from dart_ev.paths import project_root
from dart_ev.stage5.estimators import F5Field
from dart_ev.stage5.horizon import load_stage5_config
from dart_ev.stage5.vehroute_parse import parse_vehroute_traversals
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file

logger = logging.getLogger(__name__)

SCENARIOS = ("normal", "rush_hour", "night")


def _training_root() -> Path:
    return project_root() / "results" / "stage5" / "training"


def _sim_training_dir(seed: int, scenario: str) -> Path:
    """Match backgrounds.phase_out_dir('training', seed, scenario)."""
    return project_root() / "results" / "stage5" / "simulations" / "training" / f"seed_{seed}" / scenario


def _expected_training_layout(seed: int, scenario: str) -> dict[str, Path]:
    base = _sim_training_dir(int(seed), scenario)
    return {
        "vehroute": base / f"{scenario}_vehroutes.xml",
        "edgedata": base / f"{scenario}_edgedata.xml",
        "run_summary": base / "run_summary.json",
    }


def _collect_training_sources(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    seeds = list(cfg.get("seeds", {}).get("historical_training", []))
    rows: list[dict[str, Any]] = []
    for seed in seeds:
        for scenario in SCENARIOS:
            paths = _expected_training_layout(int(seed), scenario)
            rows.append({"seed": int(seed), "regime": scenario, "paths": paths})
    return rows


def _missing_blockers(sources: list[dict[str, Any]]) -> list[str]:
    blockers: list[str] = []
    for row in sources:
        vr = row["paths"]["vehroute"]
        if not vr.is_file():
            blockers.append(f"missing vehroute seed={row['seed']} regime={row['regime']}: {vr}")
    return blockers


def _f5_bin(entry_s: float, bin_s: int) -> int:
    return int((entry_s // bin_s) * bin_s)


def build_f5_field_from_training(cfg: dict[str, Any] | None = None) -> tuple[F5Field, dict[str, Any]]:
    cfg = cfg or load_stage5_config()
    est = cfg.get("estimators", {})
    bin_s = int(est.get("F5_bin_s", 300))
    min_obs = int(est.get("F5_min_obs", 3))

    sources = _collect_training_sources(cfg)
    blockers = _missing_blockers(sources)
    if blockers:
        return F5Field(bin_seconds=bin_s, min_obs=min_obs), {
            "status": "blocked",
            "blockers": blockers,
            "n_sources_expected": len(sources),
        }

    # bin accumulators: (regime, edge, bin) -> list[dur], seeds set
    bin_durs: dict[tuple[str, str, int], list[float]] = defaultdict(list)
    bin_seeds: dict[tuple[str, str, int], set[int]] = defaultdict(set)
    pool_durs: dict[tuple[str, str], list[float]] = defaultdict(list)
    pool_seeds: dict[tuple[str, str], set[int]] = defaultdict(set)
    input_hashes: dict[str, str] = {}

    for row in sources:
        vr = row["paths"]["vehroute"]
        input_hashes[str(vr)] = sha256_file(vr)
        obs, summary = parse_vehroute_traversals(vr)
        regime = row["regime"]
        seed = row["seed"]
        for o in obs:
            if not o.valid:
                continue
            b = _f5_bin(o.entry_s, bin_s)
            key = (regime, o.edge_id, b)
            bin_durs[key].append(o.duration_s)
            bin_seeds[key].add(seed)
            pkey = (regime, o.edge_id)
            pool_durs[pkey].append(o.duration_s)
            pool_seeds[pkey].add(seed)

    cells: dict[tuple[str, str, int], tuple[float, int, int, str]] = {}
    cell_rows: list[dict[str, Any]] = []
    for key, durs in bin_durs.items():
        regime, eid, b = key
        n = len(durs)
        n_seed = len(bin_seeds[key])
        mean_tt = float(np.mean(durs)) if durs else float("nan")
        level = "bin" if n >= min_obs else "insufficient"
        cells[key] = (mean_tt, n, n_seed, level)
        if n >= min_obs:
            cell_rows.append(
                {
                    "regime": regime,
                    "edge_id": eid,
                    "bin_begin_s": b,
                    "mean_tt_s": mean_tt,
                    "n_obs": n,
                    "n_seeds": n_seed,
                    "fallback": "bin",
                }
            )

    pooled: dict[tuple[str, str], tuple[float, int, int]] = {}
    pool_rows: list[dict[str, Any]] = []
    for key, durs in pool_durs.items():
        n = len(durs)
        n_seed = len(pool_seeds[key])
        mean_tt = float(np.mean(durs)) if durs else float("nan")
        pooled[key] = (mean_tt, n, n_seed)
        if n >= min_obs:
            pool_rows.append(
                {
                    "regime": key[0],
                    "edge_id": key[1],
                    "mean_tt_s": mean_tt,
                    "n_obs": n,
                    "n_seeds": n_seed,
                    "fallback": "pooled_edge_regime",
                }
            )

    field = F5Field(
        bin_seconds=bin_s,
        min_obs=min_obs,
        cells={k: v for k, v in cells.items() if v[3] == "bin"},
        pooled=pooled,
        provenance={
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "input_hashes": input_hashes,
            "training_seeds": list(cfg.get("seeds", {}).get("historical_training", [])),
        },
    )
    meta = {
        "status": "ok",
        "n_bin_cells": len(cell_rows),
        "n_pooled_edges": len(pool_rows),
        "bin_seconds": bin_s,
        "min_obs": min_obs,
    }
    return field, {"status": "ok", "field_meta": meta, "cells_export": cell_rows, "pooled_export": pool_rows}


def write_f5_artifact(field: F5Field, export: dict[str, Any], out_dir: Path | None = None) -> dict[str, Any]:
    out_dir = out_dir or (_training_root() / "f5_field")
    out_dir.mkdir(parents=True, exist_ok=True)

    if export.get("status") != "ok":
        payload = {
            "status": "blocked",
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            **{k: export[k] for k in export if k != "status"},
        }
        atomic_write_json(out_dir / "f5_field_status.json", payload)
        return payload

    doc = {
        "version": field.version,
        "bin_seconds": field.bin_seconds,
        "min_obs": field.min_obs,
        "cells": export["cells_export"],
        "pooled": export["pooled_export"],
        "provenance": field.provenance,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    json_path = out_dir / "f5_field.json"
    atomic_write_json(json_path, doc)
    doc_hash = sha256_file(json_path)

    parquet_path = out_dir / "f5_field.parquet"
    parquet_status = "skipped"
    try:
        import pandas as pd

        rows = export["cells_export"] + [
            {**r, "bin_begin_s": None, "record_type": "pooled"} for r in export["pooled_export"]
        ]
        for r in export["cells_export"]:
            r["record_type"] = "bin"
        df = pd.DataFrame(rows)
        df.to_parquet(parquet_path, index=False)
        parquet_status = "ok"
    except Exception as exc:  # noqa: BLE001 — optional parquet
        csv_path = out_dir / "f5_field.csv"
        try:
            import pandas as pd

            pd.DataFrame(export["cells_export"]).to_csv(csv_path, index=False)
            parquet_status = f"parquet_unavailable:{type(exc).__name__}; wrote_csv"
        except Exception:
            parquet_status = f"parquet_unavailable:{type(exc).__name__}"

    provenance = {
        "status": "ok",
        "f5_json": str(json_path),
        "f5_json_sha256": doc_hash,
        "f5_parquet": str(parquet_path) if parquet_path.is_file() else None,
        "parquet_status": parquet_status,
        **export.get("field_meta", {}),
    }
    atomic_write_json(out_dir / "f5_provenance.json", provenance)
    return provenance


def run_train_f5(*, force: bool = False) -> dict[str, Any]:
    """CLI entry: build F5 field when training vehroutes exist."""
    cfg = load_stage5_config()
    out_dir = _training_root() / "f5_field"
    done = out_dir / "f5_provenance.json"
    if done.is_file() and not force:
        return json.loads(done.read_text(encoding="utf-8"))

    field, export = build_f5_field_from_training(cfg)
    if export.get("status") == "blocked":
        return write_f5_artifact(field, export, out_dir)
    return write_f5_artifact(field, export, out_dir)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = run_train_f5(force=True)
    print(json.dumps(result, indent=2))