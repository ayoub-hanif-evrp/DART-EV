"""Executable confirmatory campaign infrastructure (STEP 14R-H1).

Supports dry-run manifests, development-seed smoke, checkpoints, and
strict authorization. Does not execute reserved 15xxx holdouts from smoke
entrypoints. Does not launch confirmatory-v1 or confirmatory-v2 without
explicit non-negated approval.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import tempfile
import time
import tracemalloc
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter_ns

import yaml

from dart_ev.certified import (
    BOUND_BASELINE,
    BOUND_SITE_TIME,
    VERIFICATION_EVIDENCE,
    CertifiedRequest,
    SolveMode,
    build_certificate,
    check_certificate,
    solve_model,
)
from dart_ev.certified.confirmatory_v2 import approval_is_valid  # noqa: F401 — re-exported use
from dart_ev.certified.frontier_policy import POLICY_CERTIFICATE, POLICY_CHRONOLOGICAL
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.refinement import MAINT_FULL, MAINT_INCREMENTAL
from dart_ev.certified.scalability_graphs import make_band_graph
from dart_ev.certified.static_pilot import (
    make_synthetic_graph,
    oracle_validate_exact_thresholds,
)
from dart_ev.certified.timing_contract import ms_since
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.incremental import Index


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_AMENDMENT = ROOT / "configs" / "confirmatory_campaign_v2_amendment_01.yaml"
ORIGINAL_V2 = ROOT / "configs" / "confirmatory_campaign_v2.yaml"
ORIGINAL_SHA = (
    ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2" / "protocol.sha256"
)

CERT_SPECS = {
    "cert-chrono-full": (MAINT_FULL, POLICY_CHRONOLOGICAL, BOUND_BASELINE),
    "cert-chrono-incr": (MAINT_INCREMENTAL, POLICY_CHRONOLOGICAL, BOUND_BASELINE),
    "cert-certdir-incr": (MAINT_INCREMENTAL, POLICY_CERTIFICATE, BOUND_BASELINE),
    "cert-site_time-incr": (MAINT_INCREMENTAL, POLICY_CHRONOLOGICAL, BOUND_SITE_TIME),
}


def load_config(path=None):
    path = Path(path or DEFAULT_AMENDMENT)
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    cfg["_config_path"] = str(path)
    return cfg


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_original_v2_preserved() -> dict:
    """Ensure original confirmatory-v2 freeze checksum still matches."""
    if not ORIGINAL_SHA.is_file():
        return {"ok": False, "reason": "missing original protocol.sha256"}
    recorded = ORIGINAL_SHA.read_text(encoding="utf-8").split()[0]
    live = file_sha256(ORIGINAL_V2)
    return {
        "ok": recorded == live,
        "recorded": recorded,
        "live": live,
        "path": ORIGINAL_V2.as_posix(),
    }


@dataclass
class JobCell:
    scenario_id: str
    execution_id: str
    panel: str
    seed: int
    timing_repeat_id: int
    method: str
    source: int | None = None
    k: int | None = None
    mode_id: str | None = None
    max_expansions: int | None = None
    band_id: str | None = None
    revisions: int | None = None
    service: str | None = None
    kind: str = "method_invocation"

    def to_dict(self):
        return dict(self.__dict__)


def _expand_range(lo, hi):
    return list(range(int(lo), int(hi) + 1))


def enumerate_jobs(cfg) -> list[JobCell]:
    """Deterministic experimental-cell enumeration (pre-registered selection)."""
    cells: list[JobCell] = []
    selection = cfg.get("selection_rule") or {}
    panels = cfg["panels"]

    # Panel A — correctness (may use stratified seed subset)
    pa = panels.get("A_correctness") or {}
    if pa.get("enabled", True):
        if pa.get("use_seed_range_for_enumeration") and "seed_range" in pa:
            seeds = _expand_range(*pa["seed_range"])
            if pa.get("holdout_seed_range"):
                seeds = seeds + _expand_range(*pa["holdout_seed_range"])
        else:
            seeds = list(pa.get("seeds") or [])
            if not seeds and "seed_range" in pa:
                seeds = _expand_range(*pa["seed_range"])
        if selection.get("A_seed_stride"):
            stride = int(selection["A_seed_stride"])
            seeds = seeds[::stride]
        for seed in seeds:
            for source in pa.get("sources") or [0]:
                for k in pa.get("k_values") or [1]:
                    for method in pa.get("methods") or []:
                        for service in pa.get("services") or ["rank_thresholds"]:
                            sid = f"A|s{seed}|o{source}|k{k}|{service}"
                            eid = f"{sid}|{method}|r0"
                            cells.append(JobCell(
                                scenario_id=sid,
                                execution_id=eid,
                                panel="A_correctness",
                                seed=int(seed),
                                timing_repeat_id=0,
                                method=method,
                                source=int(source),
                                k=int(k),
                                service=service,
                            ))

    # Panel B — static characterization
    pb = panels.get("B_static_characterization") or {}
    if pb.get("enabled", True):
        repeats = int(pb.get("timing_repeats", 1))
        caps = pb.get("resource_caps", {}).get("cert_max_expansions", [None])
        for seed in pb.get("seeds") or []:
            for source in pb.get("sources") or [0]:
                for k in pb.get("k_values") or [1]:
                    for mode in pb.get("modes") or [{"id": "exact", "mode": "exact"}]:
                        for method in pb.get("methods") or []:
                            method_caps = caps if method.startswith("cert-") else [None]
                            for max_exp in method_caps:
                                for rep in range(repeats):
                                    sid = (
                                        f"B|s{seed}|o{source}|k{k}|{mode['id']}|"
                                        f"cap{max_exp}"
                                    )
                                    eid = f"{sid}|{method}|r{rep}"
                                    cells.append(JobCell(
                                        scenario_id=sid,
                                        execution_id=eid,
                                        panel="B_static_characterization",
                                        seed=int(seed),
                                        timing_repeat_id=rep,
                                        method=method,
                                        source=int(source),
                                        k=int(k),
                                        mode_id=mode["id"],
                                        max_expansions=max_exp,
                                    ))

    # Panel C — dynamic
    pc = panels.get("C_dynamic_lifecycle") or {}
    if pc.get("enabled", True):
        repeats = int(pc.get("timing_repeats", 1))
        for seed in pc.get("seeds") or []:
            for m_revs in pc.get("revision_counts") or [1]:
                for method in pc.get("methods") or []:
                    for rep in range(repeats):
                        sid = f"C|s{seed}|rev{m_revs}|k{pc.get('k', 2)}"
                        eid = f"{sid}|{method}|r{rep}"
                        cells.append(JobCell(
                            scenario_id=sid,
                            execution_id=eid,
                            panel="C_dynamic_lifecycle",
                            seed=int(seed),
                            timing_repeat_id=rep,
                            method=method,
                            k=int(pc.get("k", 2)),
                            revisions=int(m_revs),
                        ))

    # Panel D — external
    pd = panels.get("D_external_synthetic") or {}
    if pd.get("enabled", True):
        for source in pd.get("sources") or [0]:
            for k in pd.get("k_values") or [1]:
                for method in pd.get("methods") or []:
                    sid = f"D|synthetic_external_v1|o{source}|k{k}"
                    eid = f"{sid}|{method}|r0"
                    cells.append(JobCell(
                        scenario_id=sid,
                        execution_id=eid,
                        panel="D_external_synthetic",
                        seed=0,
                        timing_repeat_id=0,
                        method=method,
                        source=int(source),
                        k=int(k),
                    ))

    # Panel F — scalability (staged bands; design targets)
    pf = panels.get("F_scalability") or {}
    if pf.get("enabled", True):
        repeats = int(pf.get("timing_repeats", 1))
        for band in pf.get("bands") or []:
            for seed in band.get("seeds") or []:
                for k in pf.get("k_values") or [1]:
                    for method in pf.get("methods") or []:
                        for rep in range(repeats):
                            sid = f"F|{band['id']}|s{seed}|k{k}"
                            eid = f"{sid}|{method}|r{rep}"
                            cells.append(JobCell(
                                scenario_id=sid,
                                execution_id=eid,
                                panel="F_scalability",
                                seed=int(seed),
                                timing_repeat_id=rep,
                                method=method,
                                k=int(k),
                                band_id=band["id"],
                                max_expansions=(band.get("max_expansions")),
                            ))

    # Panel E — Casablanca neighborhood (prep-only cells counted when enabled)
    pe = panels.get("E_casablanca_neighborhood") or {}
    if pe.get("enabled", True):
        for depth in pe.get("depths") or [1]:
            for method in pe.get("methods") or []:
                for max_exp in pe.get("max_expansions") or [None]:
                    sid = f"E|casa|d{depth}|cap{max_exp}"
                    eid = f"{sid}|{method}|r0"
                    cells.append(JobCell(
                        scenario_id=sid,
                        execution_id=eid,
                        panel="E_casablanca_neighborhood",
                        seed=0,
                        timing_repeat_id=0,
                        method=method,
                        max_expansions=max_exp,
                        band_id=f"depth{depth}",
                    ))

    cells.sort(key=lambda c: c.execution_id)
    return cells


def summarize_enumeration(cells: list[JobCell]) -> dict:
    scenarios = {c.scenario_id for c in cells}
    methods = {}
    panels = {}
    repeats = set()
    for c in cells:
        methods[c.method] = methods.get(c.method, 0) + 1
        panels[c.panel] = panels.get(c.panel, 0) + 1
        repeats.add((c.scenario_id, c.timing_repeat_id))
    return {
        "n_method_invocations": len(cells),
        "n_independent_scenarios": len(scenarios),
        "n_timing_repeat_slots": len(repeats),
        "n_design_cells": len({(c.scenario_id) for c in cells}),
        "n_deposited_rows_expected_if_all_complete": len(cells),
        "oracle_validations_per_exact_row": 1,
        "by_panel": panels,
        "by_method": methods,
        "note": (
            "Oracle validations are outside timers and are not method invocations. "
            "Deposited rows == completed method invocations (incl. failures)."
        ),
    }


def write_dry_run_manifest(cfg, out_dir: Path) -> dict:
    cells = enumerate_jobs(cfg)
    summary = summarize_enumeration(cells)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "campaign_id": cfg.get("campaign_id"),
        "config": cfg.get("_config_path"),
        "protocol_sha256": file_sha256(cfg["_config_path"]),
        "selection_rule": cfg.get("selection_rule"),
        "summary": summary,
        "jobs": [c.to_dict() for c in cells],
    }
    path = out_dir / "dry_run_manifest.json"
    _atomic_write_json(path, manifest)
    return manifest


def _atomic_write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name, dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _atomic_append_jsonl(path: Path, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, sort_keys=True) + "\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def environment_receipt() -> dict:
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "executable": sys.executable,
        "cwd": str(Path.cwd()),
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _build_request(mode_spec, k, source, capacity, reserve, max_expansions, policy):
    mode = mode_spec["mode"]
    if mode == "exact":
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.EXACT,
            bound_policy=policy, max_expansions=max_expansions,
        )
    if mode == "tolerance":
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.TOLERANCE,
            epsilon_ticks=int(mode_spec["epsilon_ticks"]),
            bound_policy=policy, max_expansions=max_expansions,
        )
    if mode == "known_charge":
        frac = float(mode_spec.get("battery_frac", 0.5))
        span = capacity - reserve
        battery = reserve + int(round(frac * span))
        battery = min(capacity, max(reserve, battery))
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.KNOWN_CHARGE,
            starting_charge=battery, j=int(mode_spec.get("j", 1)),
            bound_policy=policy, max_expansions=max_expansions,
        )
    raise ValueError(mode)


def _run_baseline(graph, method, source, k, mode_spec):
    """Exact / KC / tolerance matched baselines."""
    t0 = perf_counter_ns()
    if method == "index-topk":
        if mode_spec["mode"] != "exact":
            return None  # not a matched service for non-exact
        idx = Index(graph, k, all_sites=False)
        labels = idx.labels(source)
        rows = [{"threshold_wh": lab.need_wh} for lab in labels]
        status = "ok"
    elif method == "demand-driven":
        if mode_spec["mode"] != "exact":
            return None
        dem = DemandDrivenBackward(graph, k)
        labels = dem.labels(source)
        rows = [{"threshold_wh": lab.need_wh} for lab in labels]
        status = "ok"
    elif method == "forward-rank":
        if mode_spec["mode"] != "exact":
            return None
        fwd = ForwardModel(graph)
        ranked = fwd.rank_thresholds(source, k, witnesses=False)
        rows = [{"threshold_wh": r["threshold_wh"]} for r in ranked]
        status = "ok"
    elif method == "forward-known-charge":
        if mode_spec["mode"] != "known_charge":
            return None
        fwd = ForwardModel(graph)
        frac = float(mode_spec.get("battery_frac", 0.5))
        span = graph.grid.capacity_wh - graph.grid.reserve_wh
        battery = graph.grid.reserve_wh + int(round(frac * span))
        j = int(mode_spec.get("j", 1))
        out = fwd.known_charge(source, battery, j, witnesses=False)
        sites = out.get("reachable_sites") or []
        rows = [{"threshold_wh": battery, "site": s} for s in sites]
        status = (
            "CERTIFIED_FEASIBLE" if out.get("status") == "ok" else "CERTIFIED_INSUFFICIENT"
        )
    else:
        return None
    query_ms = ms_since(t0)
    return {
        "method": method,
        "status": status,
        "query_ms": query_ms,
        "cert_serialize_ms": 0.0,
        "checker_ms": 0.0,
        "total_solver_ms": query_ms,
        "total_service_ms": query_ms,
        "thresholds": rows,
        "expanded_states": None,
        "checker_accepted": True,
    }


def _run_certified(graph, method, request):
    maint, frontier, _policy = CERT_SPECS[method]
    tracemalloc.start()
    t0 = perf_counter_ns()
    result = solve_model(
        GraphReferenceModel(graph),
        request,
        bound_maintenance=maint,
        frontier_policy=frontier,
    )
    query_ms = ms_since(t0)
    t1 = perf_counter_ns()
    cert = build_certificate(graph, request, result)
    serialize_ms = ms_since(t1)
    t2 = perf_counter_ns()
    report = check_certificate(graph, cert, verification=VERIFICATION_EVIDENCE)
    checker_ms = ms_since(t2)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows = [
        {
            "threshold_wh": r.lower if r.exact else None,
            "L": r.lower,
            "U": r.upper,
        }
        for r in result.ranks
    ]
    return {
        "method": method,
        "status": result.status,
        "query_ms": query_ms,
        "cert_serialize_ms": serialize_ms,
        "checker_ms": checker_ms,
        "total_solver_ms": query_ms,
        "total_service_ms": query_ms + serialize_ms + checker_ms,
        "thresholds": rows,
        "expanded_states": result.expanded_states,
        "frontier_states": result.frontier_states,
        "n_movements": result.generated_movements,
        "peak_tracemalloc_bytes": peak,
        "checker_accepted": report.accepted,
        "checker_errors": list(report.errors),
        "stop_reason": result.stop_reason,
    }


def execute_cell(cfg, cell: JobCell, *, allow_holdout: bool = False) -> dict:
    """Execute one enumerated cell. Reserved 15xxx blocked unless allow_holdout."""
    holdout_lo = int((cfg.get("holdout_seed_block") or {}).get("lo", 15000))
    holdout_hi = int((cfg.get("holdout_seed_block") or {}).get("hi", 15999))
    if holdout_lo <= int(cell.seed) <= holdout_hi and not allow_holdout:
        raise PermissionError(
            f"refusing reserved holdout seed {cell.seed}; "
            "development smoke must use non-15xxx seeds"
        )

    started = time.time()
    budget = cfg.get("resource_budget") or {}
    per_job_s = float(budget.get("max_seconds_per_job", 30))

    mode_spec = {"id": "exact", "mode": "exact"}
    panel_cfg = cfg["panels"].get(cell.panel) or {}
    if cell.mode_id and panel_cfg.get("modes"):
        mode_spec = next(m for m in panel_cfg["modes"] if m["id"] == cell.mode_id)

    t_build = perf_counter_ns()
    if cell.panel == "F_scalability":
        graph, gmeta = make_band_graph(cell.seed, cell.band_id)
    elif cell.panel == "D_external_synthetic":
        from dart_ev.networks.synthetic_external import build_synthetic_external_graph
        graph, gmeta = build_synthetic_external_graph()
    elif cell.panel == "E_casablanca_neighborhood":
        return {
            "execution_id": cell.execution_id,
            "status": "SKIPPED_PREP_ONLY",
            "note": "Casablanca panel prep is separate; city-scale not launched in H1",
            **cell.to_dict(),
        }
    else:
        gcfg = panel_cfg.get("graph") or {
            "layers": [3], "width": [2], "capacity_choices": [24], "reserve_max": 2,
        }
        graph = make_synthetic_graph(
            cell.seed,
            layers_choices=gcfg["layers"],
            width_choices=gcfg["width"],
            capacity_choices=gcfg["capacity_choices"],
            reserve_max=gcfg["reserve_max"],
        )
        gmeta = {"n_states": len(graph.states), "n_arcs": len(graph.arcs)}
    graph_build_ms = ms_since(t_build)

    source = int(cell.source if cell.source is not None else 0)
    k = int(cell.k if cell.k is not None else 1)
    if source >= len(graph.states):
        source = 0

    row = {
        **cell.to_dict(),
        "graph_build_ms": graph_build_ms,
        "graph_meta": gmeta,
        "n_states_ref": len(graph.states),
        "n_arcs_ref": len(graph.arcs),
        "timing_contract": cfg.get("timing_contract"),
    }

    try:
        if cell.method in CERT_SPECS:
            policy = CERT_SPECS[cell.method][2]
            req = _build_request(
                mode_spec, k, source,
                graph.grid.capacity_wh, graph.grid.reserve_wh,
                cell.max_expansions, policy,
            )
            out = _run_certified(graph, cell.method, req)
        else:
            out = _run_baseline(graph, cell.method, source, k, mode_spec)
            if out is None:
                row.update({
                    "status": "SKIPPED_SERVICE_MISMATCH",
                    "note": f"{cell.method} not matched to mode {mode_spec['mode']}",
                })
                return row

        # Oracle validates recorded thresholds only.
        t_or = perf_counter_ns()
        oracle_ok = True
        if mode_spec["mode"] == "exact" and out["status"] in {"ok", "EXACT", "INSUFFICIENT_SITES"}:
            oracle_ok = oracle_validate_exact_thresholds(
                graph, source, k, out.get("thresholds") or [],
            )
        oracle_ms = ms_since(t_or)
        row.update(out)
        row["oracle_validation_ms"] = oracle_ms
        row["oracle_used_recorded_output"] = True
        row["validity_ok"] = bool(out.get("checker_accepted", True)) and oracle_ok
        if time.time() - started > per_job_s:
            row["status"] = "RESOURCE_LIMIT"
            row["stop_reason"] = "per_job_wall_clock"
    except Exception as exc:  # noqa: BLE001
        row.update({
            "status": "FAILED",
            "error": repr(exc),
            "validity_ok": False,
        })
    return row


@dataclass
class RunnerState:
    completed_ids: set = field(default_factory=set)
    rows_path: Path | None = None
    checkpoint_path: Path | None = None


def _load_checkpoint(path: Path) -> set:
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return set(data.get("completed_execution_ids") or [])


def run_smoke_dev(cfg_path=None, *, out_dir=None, resume=False) -> dict:
    """Limited development-seed smoke (never 15xxx holdouts)."""
    cfg = load_config(cfg_path)
    if cfg.get("campaign_id") not in {
        "confirmatory-v2-amendment-01",
        "confirmatory-v2-h1-dev",
    }:
        # Allow amendment configs only for smoke helper.
        if "amendment" not in str(cfg.get("campaign_id", "")):
            raise ValueError("smoke requires amendment / dev campaign config")

    out = Path(out_dir or cfg["outputs"]["smoke_root"])
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    preserved = verify_original_v2_preserved()
    if not preserved["ok"]:
        raise RuntimeError(f"original confirmatory-v2 checksum broken: {preserved}")

    dry = write_dry_run_manifest(cfg, out)
    # Execute only explicit development smoke cells.
    smoke_cells = [
        c for c in enumerate_jobs(cfg)
        if c.panel in set(cfg.get("smoke_panels") or ["B_static_characterization", "F_scalability"])
        and int(c.seed) in set(cfg.get("development_seeds") or [])
        and c.timing_repeat_id == 0
    ]
    # Cap smoke invocations.
    max_smoke = int(cfg.get("smoke_max_jobs", 24))
    smoke_cells = smoke_cells[:max_smoke]

    rows_path = out / "smoke_rows.jsonl"
    ckpt = out / "smoke_checkpoint.json"
    if not resume:
        if rows_path.exists():
            rows_path.unlink()
        if ckpt.exists():
            ckpt.unlink()
        completed = set()
    else:
        completed = _load_checkpoint(ckpt)
    results = []
    for cell in smoke_cells:
        if cell.execution_id in completed:
            continue
        row = execute_cell(cfg, cell, allow_holdout=False)
        _atomic_append_jsonl(rows_path, row)
        completed.add(cell.execution_id)
        _atomic_write_json(ckpt, {
            "completed_execution_ids": sorted(completed),
            "n": len(completed),
        })
        results.append(row)

    env = environment_receipt()
    _atomic_write_json(out / "environment.json", env)
    summary = {
        "step": "14R-H1",
        "mode": "development_smoke",
        "campaign_id": cfg.get("campaign_id"),
        "n_dry_run_jobs": dry["summary"]["n_method_invocations"],
        "dry_run_summary": dry["summary"],
        "n_smoke_executed": len(results),
        "n_validity_failures": sum(1 for r in results if r.get("validity_ok") is False),
        "n_failed": sum(1 for r in results if r.get("status") == "FAILED"),
        "original_v2_preserved": preserved,
        "protocol_sha256": file_sha256(cfg["_config_path"]),
        "holdouts_executed": False,
        "confirmatory_launched": False,
    }
    _atomic_write_json(out / "smoke_summary.json", summary)
    # Final smoke manifest
    files = {}
    for p in sorted(out.rglob("*")):
        if p.is_file():
            rel = p.relative_to(ROOT).as_posix()
            files[rel] = {"sha256": file_sha256(p), "bytes": p.stat().st_size}
    _atomic_write_json(out / "manifest.json", {"files": files, "count": len(files)})
    return summary


def run_if_authorized(config_path=None, *, approval_phrase=None, dry_run_only=False):
    cfg = load_config(config_path)
    preserved = verify_original_v2_preserved()
    if not preserved["ok"]:
        raise RuntimeError("original confirmatory-v2 freeze checksum mismatch")
    if not approval_is_valid(approval_phrase):
        raise PermissionError(
            "confirmatory execution not authorized "
            "(missing affirmative phrase or phrase contains negation)"
        )
    out = Path(cfg["outputs"]["root"])
    if not out.is_absolute():
        out = ROOT / out
    manifest = write_dry_run_manifest(cfg, out)
    if dry_run_only or cfg.get("execution_enabled") is not True:
        raise RuntimeError(
            "approval accepted but execution_enabled is false / dry_run_only. "
            f"Dry-run deposited {manifest['summary']['n_method_invocations']} jobs under {out}"
        )
    raise RuntimeError(
        "Full confirmatory execution wiring is present for dry-run/smoke only in "
        "14R-H1. Await explicit amended-campaign launch authorization beyond H1."
    )


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--config", default=str(DEFAULT_AMENDMENT))
    args = ap.parse_args()
    cfg = load_config(args.config)
    if args.dry_run or not args.smoke:
        man = write_dry_run_manifest(cfg, Path(cfg["outputs"]["root"]))
        print(json.dumps({"dry_run": man["summary"], "protocol_sha256": man["protocol_sha256"]}, indent=2))
    if args.smoke:
        print(json.dumps(run_smoke_dev(args.config), indent=2))
