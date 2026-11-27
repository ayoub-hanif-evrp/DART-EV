"""Stage 5 protocol freeze: splits, planned cases, exposure audit — before probe outcomes."""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd
import yaml

from dart_ev.data.site_filter import load_sites_for_profile
from dart_ev.network.graph import get_cached_graph
from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file


def _sha_if(path: Path) -> str | None:
    return sha256_file(path) if path.is_file() else None


def _edge_centroid(graph, edge_id: str) -> tuple[float, float] | None:
    meta = graph.edges.get(str(edge_id))
    if not meta or not meta.coords:
        return None
    xs = [c[0] for c in meta.coords]
    ys = [c[1] for c in meta.coords]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _reachable_to_any_site(graph, dest: str, site_edges: list[str]) -> bool:
    if dest not in graph.nx_digraph:
        return False
    for se in site_edges:
        if se in graph.nx_digraph and nx.has_path(graph.nx_digraph, dest, se):
            return True
    return False


def _grid_stratified_select(
    candidates: list[str],
    graph,
    *,
    n: int,
    seed: int,
    min_sep_m: float,
    exclude: set[str],
    site_edges: list[str],
) -> dict[str, Any]:
    """Equal-area grid stratification; pick one reachable edge per cell by seeded hash rank."""
    pts = []
    for e in candidates:
        if e in exclude:
            continue
        c = _edge_centroid(graph, e)
        if c is None:
            continue
        if not _reachable_to_any_site(graph, e, site_edges):
            continue
        pts.append((e, c[0], c[1]))
    if not pts:
        return {"selected": [], "bbox": None, "cells": [], "n_candidates_geo": 0}

    xs = [p[1] for p in pts]
    ys = [p[2] for p in pts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    # ~sqrt(n) cells per side for equal-area grid
    n_side = max(2, int(round(n**0.5)) + 1)
    dx = (xmax - xmin) / n_side if xmax > xmin else 1.0
    dy = (ymax - ymin) / n_side if ymax > ymin else 1.0

    cells: dict[tuple[int, int], list[tuple[str, float, float]]] = {}
    for e, x, y in pts:
        ix = min(n_side - 1, int((x - xmin) / dx)) if dx else 0
        iy = min(n_side - 1, int((y - ymin) / dy)) if dy else 0
        cells.setdefault((ix, iy), []).append((e, x, y))

    # rank cells by seeded hash for deterministic traversal
    cell_keys = sorted(cells.keys(), key=lambda k: hashlib.sha256(f"{seed}:{k[0]}:{k[1]}".encode()).hexdigest())
    selected: list[str] = []
    selected_xy: list[tuple[float, float]] = []
    cell_log = []
    for ck in cell_keys:
        if len(selected) >= n:
            break
        members = cells[ck]
        ranked = sorted(
            members,
            key=lambda t: hashlib.sha256(f"{seed}:{t[0]}".encode()).hexdigest(),
        )
        picked = None
        for e, x, y in ranked:
            if e in exclude or e in selected:
                continue
            ok_sep = True
            for sx, sy in selected_xy:
                if ((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 < min_sep_m:
                    ok_sep = False
                    break
            if ok_sep:
                picked = (e, x, y)
                break
        cell_log.append({"cell": list(ck), "n_members": len(members), "picked": picked[0] if picked else None})
        if picked:
            selected.append(picked[0])
            selected_xy.append((picked[1], picked[2]))

    # fill if short
    if len(selected) < n:
        pool = sorted(
            [p[0] for p in pts if p[0] not in selected and p[0] not in exclude],
            key=lambda e: hashlib.sha256(f"{seed}:fill:{e}".encode()).hexdigest(),
        )
        for e in pool:
            if len(selected) >= n:
                break
            c = _edge_centroid(graph, e)
            if c is None:
                continue
            ok_sep = all(((c[0] - sx) ** 2 + (c[1] - sy) ** 2) ** 0.5 >= min_sep_m for sx, sy in selected_xy)
            if ok_sep:
                selected.append(e)
                selected_xy.append(c)

    return {
        "selected": selected[:n],
        "bbox": [xmin, ymin, xmax, ymax],
        "n_side": n_side,
        "dx": dx,
        "dy": dy,
        "min_sep_m": min_sep_m,
        "n_candidates_geo": len(pts),
        "cells": cell_log,
        "selection_seed": seed,
    }


def seed_exposure_audit() -> dict[str, Any]:
    root = project_root()
    proposed = [20261211, 20261212, 20261213, 20261201, 20261202]
    found: dict[str, list] = {}
    for path in [
        root / "configs" / "stage1.yaml",
        root / "configs" / "stage2.yaml",
        root / "configs" / "stage3.yaml",
        root / "configs" / "stage4.yaml",
        root / "results" / "stage1" / "pilot_od_sample.json",
        root / "results" / "stage4" / "freeze.json",
    ]:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        hits = [s for s in proposed if str(s) in text]
        if hits:
            found[str(path.relative_to(root))] = hits
    return {
        "proposed_seeds": proposed,
        "prior_mentions": found,
        "unexposed": len(found) == 0,
        "note": "Seeds unused in Stage1–4 configs/freeze; outcome-independent.",
    }


def _write_planned_cases(
    path: Path,
    *,
    phase: str,
    dests: list[str],
    scenarios: list[str],
    departures: list[int],
    seeds: list[int],
) -> int:
    rows = []
    for seed in seeds:
        for sc in scenarios:
            for dep in departures:
                for dest in dests:
                    rows.append(
                        {
                            "phase": phase,
                            "seed": seed,
                            "scenario": sc,
                            "departure_s": dep,
                            "dest_edge": dest,
                            "case_id": f"{phase}|{seed}|{sc}|{dep}|{dest}",
                        }
                    )
    pd.DataFrame(rows).to_csv(path, index=False)
    return len(rows)


def freeze_stage5(*, force: bool = False) -> dict[str, Any]:
    root = project_root()
    out = root / "results" / "stage5"
    out.mkdir(parents=True, exist_ok=True)
    freeze_path = out / "freeze.json"
    if freeze_path.is_file() and not force:
        return json.loads(freeze_path.read_text(encoding="utf-8"))

    cfg_path = root / "configs" / "stage5.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    s4 = json.loads((root / "results" / "stage4" / "freeze.json").read_text(encoding="utf-8"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(root), text=True).strip()
    try:
        sumo_v = subprocess.check_output(["sumo", "--version"], text=True, stderr=subprocess.STDOUT).splitlines()[0]
    except Exception as e:  # noqa: BLE001
        sumo_v = f"unavailable:{e}"

    primary = list(map(str, s4["probe_destinations_dev"]))
    assert len(primary) == 12

    ods = json.loads((root / "results" / "stage1" / "pilot_od_sample.json").read_text(encoding="utf-8"))
    hold_dests = {str(x["dest_edge"]) for x in ods["holdout"]}
    hold_origs = {str(x["origin_edge"]) for x in ods["holdout"]}
    stage4_primary = set(map(str, s4["primary_destinations"]))
    spatial_legacy = set(map(str, s4.get("spatial_holdout_destinations") or []))

    sites = load_sites_for_profile(
        cfg["vehicle"]["primary_profile"],
        conservative=True,
        inventory_version=cfg["inventory"]["version"],
    )
    site_edges = [str(s.get("snapped_edge") or "") for s in sites if s.get("snapped_edge")]

    graph = get_cached_graph()
    # candidate pool: edges in largest SCC with coords
    scc = max(nx.strongly_connected_components(graph.nx_digraph), key=len)
    candidates = [e for e in scc if e in graph.edges and graph.edges[e].coords]

    exclude_cal = set(primary) | hold_dests | hold_origs | spatial_legacy
    cal_sel = _grid_stratified_select(
        candidates,
        graph,
        n=int(cfg["split"]["n_calibration"]),
        seed=int(cfg["seeds"]["estimator_calibration"]),
        min_sep_m=800.0,
        exclude=exclude_cal,
        site_edges=site_edges,
    )
    calibration = list(cal_sel["selected"])

    exclude_spatial = exclude_cal | set(calibration) | stage4_primary
    spat_sel = _grid_stratified_select(
        candidates,
        graph,
        n=int(cfg["split"]["n_spatial"]),
        seed=int(cfg["seeds"]["estimator_calibration"]) + 17,
        min_sep_m=1000.0,
        exclude=exclude_spatial,
        site_edges=site_edges,
    )
    spatial = list(spat_sel["selected"])

    scenarios = list(cfg["split"]["scenarios"])
    deps = list(cfg["split"]["departures_seconds"])
    train_seeds = list(cfg["seeds"]["historical_training"])
    cal_seed = int(cfg["seeds"]["estimator_calibration"])
    test_seeds = list(cfg["seeds"]["final_evaluation"])

    n_primary = _write_planned_cases(
        out / "planned_cases_primary.csv",
        phase="primary_test",
        dests=primary,
        scenarios=scenarios,
        departures=deps,
        seeds=test_seeds,
    )
    n_cal = _write_planned_cases(
        out / "planned_cases_calibration.csv",
        phase="calibration",
        dests=calibration,
        scenarios=scenarios,
        departures=deps,
        seeds=[cal_seed],
    )
    n_spatial = _write_planned_cases(
        out / "planned_cases_spatial.csv",
        phase="spatial_test",
        dests=spatial,
        scenarios=scenarios,
        departures=deps,
        seeds=test_seeds,
    )

    # BR subset: 12 dest × 3 regimes × dep 1500; 18 per seed by alternating dest×regime index
    br_rows = []
    pairs = [(d, sc) for d in primary for sc in scenarios]
    for i, (d, sc) in enumerate(pairs):
        seed = test_seeds[i % 2]
        br_rows.append(
            {
                "phase": "primary_test",
                "seed": seed,
                "scenario": sc,
                "departure_s": int(cfg["split"]["br_subset_departure_s"]),
                "dest_edge": d,
                "case_id": f"primary_test|{seed}|{sc}|{cfg['split']['br_subset_departure_s']}|{d}",
                "br_index": i,
            }
        )
    pd.DataFrame(br_rows).to_csv(out / "planned_cases_br_subset.csv", index=False)

    exposure = seed_exposure_audit()
    atomic_write_json(out / "exposure_audit.json", exposure)

    split = {
        "primary_destinations": primary,
        "calibration_destinations": calibration,
        "spatial_destinations": spatial,
        "legacy_holdout_destinations": sorted(hold_dests),
        "legacy_holdout_origins": sorted(hold_origs),
        "legacy_spatial_holdout": sorted(spatial_legacy),
        "legacy_holdouts_locked": True,
        "holdout_unsealed": False,
        "calibration_selection": cal_sel,
        "spatial_selection": spat_sel,
        "planned_counts": {
            "primary": n_primary,
            "calibration": n_cal,
            "spatial": n_spatial,
            "br_subset": len(br_rows),
            "expected_primary": 12 * 3 * 3 * 2,
            "expected_calibration": 6 * 3 * 3 * 1,
            "expected_spatial": 6 * 3 * 3 * 2,
            "expected_br": 36,
        },
        "seeds": {
            "historical_training": train_seeds,
            "estimator_calibration": cal_seed,
            "final_evaluation": test_seeds,
        },
        "no_migration": True,
    }
    atomic_write_json(out / "split_manifest.json", split)

    # pairwise min distances among spatial/cal
    def _min_sep(ids: list[str]) -> float | None:
        coords = [_edge_centroid(graph, e) for e in ids]
        coords = [c for c in coords if c]
        best = None
        for i in range(len(coords)):
            for j in range(i + 1, len(coords)):
                d = ((coords[i][0] - coords[j][0]) ** 2 + (coords[i][1] - coords[j][1]) ** 2) ** 0.5
                best = d if best is None else min(best, d)
        return best

    doc = {
        "status": "frozen",
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "git_head_at_freeze": head,
        "starting_commit": cfg.get("starting_commit"),
        "reviewed_remote_head": "51438b4eacb1f6b1c1e6b8ee54369a1d74e557c8",
        "python": sys.version,
        "platform": platform.platform(),
        "sumo": sumo_v,
        "config": cfg,
        "hashes": {
            "stage5_yaml": _sha_if(cfg_path),
            "stage4_freeze": _sha_if(root / "results" / "stage4" / "freeze.json"),
            "stage4_handoff": _sha_if(root / "reports" / "PROMPT_04_HANDOFF.md"),
            "historical_audit_summary": _sha_if(out / "historical_audit" / "historical_audit_summary.json"),
            "pilot_od_sample": _sha_if(root / "results" / "stage1" / "pilot_od_sample.json"),
        },
        "exposure_audit": exposure,
        "primary_destinations": primary,
        "calibration_destinations": calibration,
        "spatial_destinations": spatial,
        "calibration_min_sep_m": _min_sep(calibration),
        "spatial_min_sep_m": _min_sep(spatial),
        "legacy_holdouts_locked": True,
        "holdout_unsealed": False,
        "estimators": ["F0", "F1", "F2", "F3", "F4", "F5", "F6"],
        "policies": list(cfg["policies"]) + (["BR"] if cfg.get("br_enabled") else []),
        "gates_v5": cfg["gates_v5"],
        "endpoint_convention": cfg["endpoint_convention"],
        "planned_counts": split["planned_counts"],
        "site_ids": [str(s.get("canonical_id")) for s in sites],
        "site_edges": site_edges,
        "note": (
            "Measurement-validation freeze before calibration labels and test probes. "
            "Seeds are SUMO replications of fixed published demand, not independent demand days. "
            "Stage04 DESCRIPTIVE-ONLY and Gate C FAIL holdouts remain locked."
        ),
    }
    atomic_write_json(freeze_path, doc)

    protocol = root / "reports" / "stage5" / "PROTOCOL_FREEZE.md"
    protocol.parent.mkdir(parents=True, exist_ok=True)
    protocol.write_text(
        "\n".join(
            [
                "# Stage 5 protocol freeze",
                "",
                f"- Frozen UTC: `{doc['frozen_utc']}`",
                f"- Git HEAD: `{head}`",
                f"- Primary destinations (12): `{', '.join(primary)}`",
                f"- Calibration destinations (6): `{', '.join(calibration)}`",
                f"- Spatial destinations (6): `{', '.join(spatial)}`",
                f"- Planned primary cases: {n_primary} (expected 216)",
                f"- Planned calibration cases: {n_cal} (expected 54)",
                f"- Planned spatial cases: {n_spatial} (expected 108)",
                f"- BR subset: {len(br_rows)} (expected 36)",
                f"- Seeds unexposed in prior stages: {exposure['unexposed']}",
                "- Legacy holdouts locked: true",
                "- Estimators F0–F6; policies B1/B2/B3/BH; BR on predeclared subset",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return doc


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    doc = freeze_stage5(force=args.force)
    print(json.dumps({k: doc[k] for k in ("status", "frozen_utc", "git_head_at_freeze", "planned_counts", "primary_destinations", "calibration_destinations", "spatial_destinations")}, indent=2))
