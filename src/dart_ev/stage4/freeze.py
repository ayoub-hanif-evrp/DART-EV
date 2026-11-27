"""Stage 4 freeze: protocol hash, overlap audit, prior evidence manifest."""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file


def _sha_if(path: Path) -> str | None:
    return sha256_file(path) if path.is_file() else None


def overlap_audit() -> dict[str, Any]:
    root = project_root()
    primary = json.loads((root / "results" / "stage3" / "prior_evidence_manifest.json").read_text(encoding="utf-8"))
    dests = list(primary["primary_destinations"])
    ods = json.loads((root / "results" / "stage1" / "pilot_od_sample.json").read_text(encoding="utf-8"))
    hold_dests = sorted({str(x["dest_edge"]) for x in ods["holdout"]})
    hold_origs = sorted({str(x["origin_edge"]) for x in ods["holdout"]})
    pset = set(map(str, dests))
    hset = set(hold_dests)
    overlap = sorted(pset & hset)
    unseen = sorted(hset - pset)
    # Additional spatial cohort: holdout origin edges not in primary dests (outcome-independent)
    extra_spatial = sorted(set(hold_origs) - pset - hset)
    return {
        "n_primary_destinations": len(dests),
        "n_holdout_ods": len(ods["holdout"]),
        "n_holdout_dest_unique": len(hset),
        "n_overlap_dest_edges": len(overlap),
        "overlap_dest_edges": overlap,
        "n_unseen_holdout_dests": len(unseen),
        "unseen_holdout_dests": unseen,
        "extra_spatial_from_holdout_origins": extra_spatial[:20],
        "n_extra_spatial_candidates": len(extra_spatial),
        "validation_mode": "temporal_primary_spatial_limited" if len(unseen) < 8 else "spatial_and_temporal",
        "note": (
            "OD holdout split is not a destination split. "
            f"Only {len(unseen)} holdout dest edges are absent from the Stage3 primary 45."
        ),
    }


def freeze_stage4(*, force: bool = False) -> dict[str, Any]:
    root = project_root()
    out_dir = root / "results" / "stage4"
    out_dir.mkdir(parents=True, exist_ok=True)
    freeze_path = out_dir / "freeze.json"
    if freeze_path.is_file() and not force:
        return json.loads(freeze_path.read_text(encoding="utf-8"))

    cfg_path = root / "configs" / "stage4.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(root), text=True).strip()
    try:
        sumo_v = subprocess.check_output(["sumo", "--version"], text=True, stderr=subprocess.STDOUT).splitlines()[0]
    except Exception as e:  # noqa: BLE001
        sumo_v = f"unavailable:{e}"

    overlap = overlap_audit()
    primary = json.loads((root / "results" / "stage3" / "prior_evidence_manifest.json").read_text(encoding="utf-8"))

    # Deterministic geographically-spread probe destinations (hash of edge id)
    dests = list(map(str, primary["primary_destinations"]))
    ranked = sorted(dests, key=lambda e: sha256_file.__module__ and __import__("hashlib").sha256(e.encode()).hexdigest())
    # spread: take every k-th after sorting by hash
    n_probe = int(cfg["cohort"]["probe_n_destinations"])
    step = max(1, len(ranked) // n_probe)
    probe_dests = [ranked[i * step] for i in range(n_probe)]

    unseen = overlap["unseen_holdout_dests"]
    # Expand spatial cohort outcome-independently from holdout origins if needed
    spatial = list(unseen)
    for e in overlap["extra_spatial_from_holdout_origins"]:
        if len(spatial) >= int(cfg["cohort"]["probe_holdout_n_destinations"]):
            break
        if e not in spatial and e not in dests:
            spatial.append(e)

    hashes = {
        "stage4_yaml": _sha_if(cfg_path),
        "stage3_handoff": _sha_if(root / "reports" / "PROMPT_03_HANDOFF.md"),
        "stage3_primary_cases": _sha_if(root / "results" / "stage3" / "primary_cases.csv"),
        "stage3_decision_gates": _sha_if(root / "reports" / "stage3" / "DECISION_GATES.json"),
        "pilot_od_sample": _sha_if(root / "results" / "stage1" / "pilot_od_sample.json"),
        "prior_evidence_manifest": _sha_if(root / "results" / "stage3" / "prior_evidence_manifest.json"),
    }

    doc = {
        "status": "frozen",
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "config_frozen_utc": cfg.get("frozen_utc"),
        "git_head_at_freeze": head,
        "reviewed_remote_head": cfg.get("starting_commit"),
        "python": sys.version,
        "platform": platform.platform(),
        "sumo": sumo_v,
        "config": cfg,
        "hashes": hashes,
        "overlap_audit": overlap,
        "primary_destinations": dests,
        "probe_destinations_dev": probe_dests,
        "spatial_holdout_destinations": spatial,
        "holdout_unsealed": False,
        "holdout_unseal_utc": None,
    }
    atomic_write_json(freeze_path, doc)
    atomic_write_json(out_dir / "overlap_manifest.json", overlap)
    atomic_write_json(out_dir / "cohort_manifest.json", {
        "primary_destinations": dests,
        "probe_destinations_dev": probe_dests,
        "spatial_holdout_destinations": spatial,
        "scenarios_development": cfg["cohort"]["scenarios_development"],
        "scenarios_holdout": cfg["cohort"]["scenarios_holdout"],
        "departures_seconds": cfg["cohort"]["departures_seconds"],
    })
    reports = root / "reports" / "stage4"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "PROTOCOL_STAGE4.md").write_text(
        f"""# Stage 4 Protocol (frozen)

Frozen UTC (config): `{cfg.get('frozen_utc')}`  
Freeze artifact UTC: `{doc['frozen_utc']}`  
Starting/reviewed commit: `{cfg.get('starting_commit')}`  
Git HEAD at freeze: `{head}`

## Cohort
- 45 Stage3 primary destinations; regimes normal/rush_hour/night; departures 900/1500/2100
- Continuation SOC 30%, margin 5%, Type2 3-site inventory, age 300 s, deadlines 5–30 min (primary 15)
- Corrected retrospective: **sequential entry-time** with horizon censoring (drainage horizon 7200 s)
- Stage3 frozen-departure field estimates preserved as comparison columns only
- Holdout scenarios friday_prayer / ramadan_iftar locked until development decision finalized
- Overlap: {overlap['n_overlap_dest_edges']}/{overlap['n_primary_destinations']} dest edges shared with holdout ODs; unseen holdout dests={overlap['n_unseen_holdout_dests']} → **{overlap['validation_mode']}**

## Gates
V / P / C / M / H as in `configs/stage4.yaml` (no post-outcome threshold changes).
""",
        encoding="utf-8",
    )
    return doc


def unseal_holdouts(*, override: bool = False) -> dict[str, Any]:
    from dart_ev.stage5.holdout_guard import (
        HoldoutReleaseBlockedError,
        assert_holdout_release_allowed,
        holdout_release_allowed,
    )

    try:
        guard = assert_holdout_release_allowed(override=override)
    except HoldoutReleaseBlockedError as e:
        _, detail = holdout_release_allowed(override=override)
        return {"unsealed": False, "blocked": True, "reason": str(e), "guard": detail}
    root = project_root()
    freeze_path = root / "results" / "stage4" / "freeze.json"
    doc = json.loads(freeze_path.read_text(encoding="utf-8"))
    doc["holdout_unsealed"] = True
    doc["holdout_unseal_utc"] = datetime.now(timezone.utc).isoformat()
    doc["holdout_unseal_guard"] = guard
    atomic_write_json(freeze_path, doc)
    return {"unsealed": True, "utc": doc["holdout_unseal_utc"], "guard": guard}
