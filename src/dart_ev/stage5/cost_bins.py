"""Load Stage 5 seeded edgeData into EdgeCostModel with horizon metadata."""
from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

from dart_ev.network.graph import NetworkGraph
from dart_ev.stage5.backgrounds import phase_out_dir
from dart_ev.stage5.horizon import horizon_from_config, parse_edgedata_with_horizon
from dart_ev.traffic.costs import EdgeCostModel
from dart_ev.util.hashing import sha256_file


def load_stage5_cost_model(
    graph: NetworkGraph,
    phase: str,
    seed: int,
    scenario: str,
    *,
    cfg: dict[str, Any] | None = None,
) -> EdgeCostModel:
    base = phase_out_dir(phase, seed, scenario)
    edgedata = base / f"{scenario}_edgedata.xml"
    hz = horizon_from_config(cfg)
    cache = base / f"interval_table_{hz.bin_seconds}.pkl"
    meta_path = base / f"interval_table_{hz.bin_seconds}.meta.json"
    sha = sha256_file(edgedata) if edgedata.is_file() else None
    if cache.is_file() and meta_path.is_file() and edgedata.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("source_sha256") == sha:
            with cache.open("rb") as f:
                table = pickle.load(f)
            return EdgeCostModel(graph, interval_table=table, bin_seconds=hz.bin_seconds)

    table, hz2 = parse_edgedata_with_horizon(edgedata, horizon=hz, cfg=cfg)
    with cache.open("wb") as f:
        pickle.dump(table, f, protocol=4)
    meta_path.write_text(
        json.dumps(
            {
                "source_sha256": sha,
                "bin_seconds": hz2.bin_seconds,
                "configured_end_s": hz2.configured_end_s,
                "last_positive_sample_end_s": hz2.last_positive_sample_end_s,
                "n_bins": len(table),
                "phase": phase,
                "seed": seed,
                "scenario": scenario,
                "horizon": hz2.to_dict(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (base / "horizon_parse.json").write_text(json.dumps(hz2.to_dict(), indent=2), encoding="utf-8")
    return EdgeCostModel(graph, interval_table=table, bin_seconds=hz2.bin_seconds)


def load_stage5_cost_bins(
    phase: str,
    seed: int,
    scenario: str,
    *,
    bin_seconds: int = 60,
    configured_end_s: float = 7200.0,
) -> dict[int, dict[str, dict[str, float]]]:
    """Legacy dict bins for callers that still expect scenario_bins."""
    from dart_ev.network.graph import get_cached_graph

    model = load_stage5_cost_model(
        get_cached_graph(),
        phase,
        seed,
        scenario,
        cfg={"simulation": {"total_horizon_s": configured_end_s, "bin_seconds": bin_seconds}},
    )
    return model.scenario_bins


def background_paths(phase: str, seed: int, scenario: str) -> dict[str, Path]:
    base = phase_out_dir(phase, seed, scenario)
    return {
        "base": base,
        "edgedata": base / f"{scenario}_edgedata.xml",
        "vehroute": base / f"{scenario}_vehroutes.xml",
        "tripinfo": base / f"{scenario}_tripinfo.xml",
        "summary": base / f"{scenario}_summary.xml",
        "run_summary": base / "run_summary.json",
    }
