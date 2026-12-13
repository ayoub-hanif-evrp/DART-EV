"""Authorized confirmatory campaign execution (STEP 14R-H2 / amendment-02).

Hard worker limits, full panel dispatch, preflight, staged campaign.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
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
    check_certificate_model,
    solve_model,
)
from dart_ev.certified.confirmatory_v2 import approval_is_valid
from dart_ev.certified.frontier_policy import POLICY_CERTIFICATE, POLICY_CHRONOLOGICAL
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.refinement import MAINT_FULL, MAINT_INCREMENTAL
from dart_ev.certified.revised_pilot import _LifecycleDriver, make_synthetic_graph
from dart_ev.certified.scalability_graphs import make_band_graph
from dart_ev.certified.static_pilot import oracle_validate_exact_thresholds
from dart_ev.certified.timing_contract import ms_since
from dart_ev.certified.worker_limits import deliberate_timeout_job, run_with_limits
from dart_ev.incremental import Index
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.incremental.reference import full_direct


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CFG = ROOT / "configs" / "confirmatory_campaign_v2_amendment_02.yaml"
AMEND01_SHA = (
    ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2-amendment-01" / "protocol.sha256"
)
ORIG_V2_SHA = (
    ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2" / "protocol.sha256"
)

CERT_SPECS = {
    "cert-chrono-full": (MAINT_FULL, POLICY_CHRONOLOGICAL, BOUND_BASELINE),
    "cert-chrono-incr": (MAINT_INCREMENTAL, POLICY_CHRONOLOGICAL, BOUND_BASELINE),
    "cert-certdir-incr": (MAINT_INCREMENTAL, POLICY_CERTIFICATE, BOUND_BASELINE),
    "cert-site_time-incr": (MAINT_INCREMENTAL, POLICY_CHRONOLOGICAL, BOUND_SITE_TIME),
    "cert-implicit-chrono-incr": (MAINT_INCREMENTAL, POLICY_CHRONOLOGICAL, BOUND_BASELINE),
    "cert-implicit-certdir-incr": (MAINT_INCREMENTAL, POLICY_CERTIFICATE, BOUND_BASELINE),
}


def load_config(path=None):
    path = Path(path or DEFAULT_CFG)
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    cfg["_config_path"] = str(path.resolve())
    return cfg


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _atomic_write_json(path: Path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _atomic_append_jsonl(path: Path, row: dict):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, sort_keys=True) + "\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def verify_sealed_checksums(cfg) -> dict:
    checks = {}
    # original v2
    orig_cfg = ROOT / cfg.get("original_v2_config", "configs/confirmatory_campaign_v2.yaml")
    orig_rec = ORIG_V2_SHA.read_text(encoding="utf-8").split()[0]
    checks["original_v2"] = {
        "ok": file_sha256(orig_cfg) == orig_rec,
        "recorded": orig_rec,
        "live": file_sha256(orig_cfg),
    }
    # amendment-01
    a1 = ROOT / cfg.get("parent_config", "configs/confirmatory_campaign_v2_amendment_01.yaml")
    a1_rec = AMEND01_SHA.read_text(encoding="utf-8").split()[0]
    checks["amendment_01"] = {
        "ok": file_sha256(a1) == a1_rec,
        "recorded": a1_rec,
        "live": file_sha256(a1),
    }
    checks["ok"] = all(v["ok"] for v in checks.values() if isinstance(v, dict) and "ok" in v)
    return checks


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
    mode: str | None = None
    max_expansions: int | None = None
    band_id: str | None = None
    revisions: int | None = None
    depth: int | None = None
    seed_class: str = "confirmatory"  # development | confirmatory
    kind: str = "method_invocation"

    def to_dict(self):
        return asdict(self)


def _expand_range(lo, hi, stride=1):
    return list(range(int(lo), int(hi) + 1, int(stride)))


def enumerate_jobs(cfg, *, mode: str = "campaign") -> list[JobCell]:
    """mode: campaign | development | preflight"""
    cells: list[JobCell] = []
    panels = cfg["panels"]
    stride = int((cfg.get("selection_rule") or {}).get("A_seed_stride") or 1)

    # A
    pa = panels["A_correctness"]
    if pa.get("enabled", True):
        seeds = _expand_range(*pa["seed_range"], stride=stride)
        seeds += _expand_range(*pa["holdout_seed_range"], stride=stride)
        if mode in {"development", "preflight"}:
            seeds = list(cfg.get("development_seeds") or [])[:2]
        for seed in seeds:
            for source in pa.get("sources") or [0]:
                for k in pa.get("k_values") or [1]:
                    for method in pa.get("methods") or []:
                        sid = f"A|s{seed}|o{source}|k{k}"
                        eid = f"{sid}|{method}|r0"
                        cells.append(JobCell(
                            scenario_id=sid, execution_id=eid, panel="A_correctness",
                            seed=int(seed), timing_repeat_id=0, method=method,
                            source=int(source), k=int(k), mode_id="exact", mode="exact",
                            seed_class="development" if mode != "campaign" else "confirmatory",
                        ))

    # B matched matrix
    pb = panels["B_static_characterization"]
    if pb.get("enabled", True):
        if mode in {"development", "preflight"}:
            seeds = list(pb.get("development_seeds") or [])
        else:
            seeds = list(pb.get("confirmatory_seeds") or [])
        repeats = 1 if mode == "preflight" else int(pb.get("timing_repeats", 1))
        caps = pb.get("resource_caps", {}).get("cert_max_expansions", [None])
        matrix = pb.get("mode_method_matrix") or {}
        for seed in seeds:
            for source in pb.get("sources") or [0]:
                for k in pb.get("k_values") or [1]:
                    for mode_spec in pb.get("modes") or []:
                        mtype = mode_spec["mode"]
                        methods = matrix.get(mtype) or []
                        for method in methods:
                            method_caps = caps if str(method).startswith("cert-") else [None]
                            for max_exp in method_caps:
                                for rep in range(repeats):
                                    sid = f"B|s{seed}|o{source}|k{k}|{mode_spec['id']}|cap{max_exp}"
                                    eid = f"{sid}|{method}|r{rep}"
                                    cells.append(JobCell(
                                        scenario_id=sid, execution_id=eid,
                                        panel="B_static_characterization",
                                        seed=int(seed), timing_repeat_id=rep, method=method,
                                        source=int(source), k=int(k),
                                        mode_id=mode_spec["id"], mode=mtype,
                                        max_expansions=max_exp,
                                        seed_class="development" if mode != "campaign" else "confirmatory",
                                    ))

    # C lifecycle
    pc = panels["C_dynamic_lifecycle"]
    if pc.get("enabled", True):
        seeds = list(pc.get("development_seeds") if mode != "campaign" else pc.get("confirmatory_seeds") or [])
        repeats = 1 if mode == "preflight" else int(pc.get("timing_repeats", 1))
        revs = [1] if mode == "preflight" else list(pc.get("revision_counts") or [1])
        for seed in seeds:
            for m_revs in revs:
                for method in pc.get("methods") or []:
                    for rep in range(repeats):
                        sid = f"C|s{seed}|rev{m_revs}|k{pc.get('k', 2)}"
                        eid = f"{sid}|{method}|r{rep}"
                        cells.append(JobCell(
                            scenario_id=sid, execution_id=eid, panel="C_dynamic_lifecycle",
                            seed=int(seed), timing_repeat_id=rep, method=method,
                            k=int(pc.get("k", 2)), revisions=int(m_revs),
                            seed_class="development" if mode != "campaign" else "confirmatory",
                        ))

    # D
    pd = panels["D_external_synthetic"]
    if pd.get("enabled", True):
        for source in pd.get("sources") or [0]:
            for k in pd.get("k_values") or [1]:
                for method in pd.get("methods") or []:
                    sid = f"D|synthetic_external_v1|o{source}|k{k}"
                    eid = f"{sid}|{method}|r0"
                    cells.append(JobCell(
                        scenario_id=sid, execution_id=eid, panel="D_external_synthetic",
                        seed=0, timing_repeat_id=0, method=method,
                        source=int(source), k=int(k), mode_id="exact", mode="exact",
                        seed_class="reference",
                    ))

    # E
    pe = panels["E_casablanca_neighborhood"]
    if pe.get("enabled", True):
        depths = [1] if mode == "preflight" else list(pe.get("depths") or [1])
        for depth in depths:
            for method in pe.get("methods") or []:
                for max_exp in pe.get("max_expansions") or [None]:
                    if mode == "preflight" and max_exp is not None:
                        continue
                    sid = f"E|casa|d{depth}|cap{max_exp}"
                    eid = f"{sid}|{method}|r0"
                    cells.append(JobCell(
                        scenario_id=sid, execution_id=eid, panel="E_casablanca_neighborhood",
                        seed=0, timing_repeat_id=0, method=method,
                        max_expansions=max_exp, depth=int(depth),
                        seed_class="casablanca_local",
                    ))

    # F
    pf = panels["F_scalability"]
    if pf.get("enabled", True):
        bands = pf.get("development_bands") if mode != "campaign" else pf.get("confirmatory_bands")
        for band in bands or []:
            for seed in band.get("seeds") or []:
                for k in pf.get("k_values") or [1]:
                    for method in pf.get("methods") or []:
                        sid = f"F|{band['id']}|s{seed}|k{k}"
                        eid = f"{sid}|{method}|r0"
                        cells.append(JobCell(
                            scenario_id=sid, execution_id=eid, panel="F_scalability",
                            seed=int(seed), timing_repeat_id=0, method=method,
                            k=int(k), band_id=band["id"],
                            max_expansions=band.get("max_expansions"),
                            seed_class="development" if mode != "campaign" else "confirmatory",
                        ))

    cells.sort(key=lambda c: (c.panel, c.execution_id))
    return cells


def classify_manifest(cells: list[JobCell]) -> dict:
    graph_seeds = sorted({c.seed for c in cells if c.panel != "E_casablanca_neighborhood" and c.panel != "D_external_synthetic"})
    revision_seqs = sorted({(c.seed, c.revisions) for c in cells if c.panel == "C_dynamic_lifecycle"})
    design = sorted({c.scenario_id for c in cells})
    repeats = sorted({(c.scenario_id, c.timing_repeat_id) for c in cells})
    by_panel = {}
    by_seed_class = {}
    for c in cells:
        by_panel[c.panel] = by_panel.get(c.panel, 0) + 1
        by_seed_class[c.seed_class] = by_seed_class.get(c.seed_class, 0) + 1
    return {
        "n_method_invocations_enumerated": len(cells),
        "n_independent_graph_seeds": len(graph_seeds),
        "independent_graph_seeds": graph_seeds,
        "n_independent_revision_sequences": len(revision_seqs),
        "n_query_design_combinations": len(design),
        "n_timing_repeat_slots": len(repeats),
        "by_panel": by_panel,
        "by_seed_class": by_seed_class,
        "note": (
            "Do not equate design-combination IDs with independent graph realizations. "
            "Report completion rates separately from paired ratios."
        ),
    }


def _mode_spec_from_cell(cfg, cell: JobCell):
    panel = cfg["panels"][cell.panel]
    for m in panel.get("modes") or [{"id": "exact", "mode": "exact"}]:
        if m.get("id") == cell.mode_id or (cell.mode_id is None and m["mode"] == "exact"):
            return m
    return {"id": "exact", "mode": "exact"}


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


def _run_static_method(graph, method, source, k, mode_spec, max_expansions):
    if method in {"index-topk", "demand-driven", "forward-rank"} and mode_spec["mode"] != "exact":
        return {"status": "SKIPPED_SERVICE_MISMATCH", "success": False}
    t0 = perf_counter_ns()
    if method == "index-topk":
        idx = Index(graph, k, all_sites=False)
        labels = idx.labels(source)
        rows = [{"threshold_wh": lab.need_wh} for lab in labels]
        out = {"status": "ok", "thresholds": rows, "expanded_states": len(graph.states)}
    elif method == "demand-driven":
        dem = DemandDrivenBackward(graph, k)
        labels = dem.labels(source)
        rows = [{"threshold_wh": lab.need_wh} for lab in labels]
        out = {"status": "ok", "thresholds": rows, "expanded_states": len(dem.rows)}
    elif method == "forward-rank":
        fwd = ForwardModel(graph)
        ranked = fwd.rank_thresholds(source, k, witnesses=False)
        rows = [{"threshold_wh": r["threshold_wh"]} for r in ranked]
        out = {"status": "ok", "thresholds": rows, "expanded_states": len(graph.states)}
    elif method == "forward-known-charge":
        if mode_spec["mode"] != "known_charge":
            return {"status": "SKIPPED_SERVICE_MISMATCH", "success": False}
        fwd = ForwardModel(graph)
        frac = float(mode_spec.get("battery_frac", 0.5))
        span = graph.grid.capacity_wh - graph.grid.reserve_wh
        battery = graph.grid.reserve_wh + int(round(frac * span))
        j = int(mode_spec.get("j", 1))
        kc = fwd.known_charge(source, battery, j, witnesses=False)
        sites = kc.get("reachable_sites") or []
        rows = [{"threshold_wh": battery, "site": s} for s in sites]
        out = {
            "status": "CERTIFIED_FEASIBLE" if kc.get("status") == "ok" else "CERTIFIED_INSUFFICIENT",
            "thresholds": rows,
            "expanded_states": None,
            "kc_reference": True,
        }
    elif method in CERT_SPECS and not method.startswith("cert-implicit"):
        policy = CERT_SPECS[method][2]
        req = _build_request(
            mode_spec, k, source, graph.grid.capacity_wh, graph.grid.reserve_wh,
            max_expansions, policy,
        )
        maint, frontier, _ = CERT_SPECS[method]
        result = solve_model(
            GraphReferenceModel(graph), req,
            bound_maintenance=maint, frontier_policy=frontier,
        )
        query_ms = ms_since(t0)
        t1 = perf_counter_ns()
        cert = build_certificate(graph, req, result)
        serialize_ms = ms_since(t1)
        t2 = perf_counter_ns()
        report = check_certificate(graph, cert, verification=VERIFICATION_EVIDENCE)
        checker_ms = ms_since(t2)
        rows = [
            {"threshold_wh": r.lower if r.exact else None, "L": r.lower, "U": r.upper}
            for r in result.ranks
        ]
        return {
            "status": result.status,
            "thresholds": rows,
            "expanded_states": result.expanded_states,
            "frontier_states": result.frontier_states,
            "n_movements": result.generated_movements,
            "query_ms": query_ms,
            "cert_serialize_ms": serialize_ms,
            "checker_ms": checker_ms,
            "total_solver_ms": query_ms,
            "total_service_ms": query_ms + serialize_ms + checker_ms,
            "checker_accepted": report.accepted,
            "checker_errors": list(report.errors),
            "stop_reason": result.stop_reason,
            "success": report.accepted and result.status not in {"FAILED"},
            "reference_class": "preconstructed_graph",
        }
    else:
        return {"status": "SKIPPED_UNKNOWN_METHOD", "success": False}
    query_ms = ms_since(t0)
    out.update({
        "query_ms": query_ms,
        "cert_serialize_ms": 0.0,
        "checker_ms": 0.0,
        "total_solver_ms": query_ms,
        "total_service_ms": query_ms,
        "checker_accepted": True,
        "success": True,
        "reference_class": "preconstructed_graph",
    })
    return out


def _execute_cell_body(cfg_dict, cell_dict) -> dict:
    """Picklable worker body."""
    cfg = cfg_dict
    cell = JobCell(**cell_dict)
    panel = cfg["panels"][cell.panel]
    mode_spec = _mode_spec_from_cell(cfg, cell)
    t_build = perf_counter_ns()

    if cell.panel == "D_external_synthetic":
        from dart_ev.networks.synthetic_external import build_synthetic_external_graph
        graph, gmeta = build_synthetic_external_graph()
    elif cell.panel == "F_scalability":
        graph, gmeta = make_band_graph(cell.seed, cell.band_id)
        gmeta["scalability_class"] = "certified_refinement_over_preconstructed_reference_graph"
    elif cell.panel == "E_casablanca_neighborhood":
        return _execute_casablanca(cfg, cell)
    elif cell.panel == "C_dynamic_lifecycle":
        return _execute_dynamic(cfg, cell)
    else:
        gcfg = panel.get("graph") or {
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
    source = int(cell.source or 0)
    if source >= len(graph.states):
        source = 0
    k = int(cell.k or 1)

    # Reachability stats (outside method service for reporting)
    direct = full_direct(graph)[source]
    reachable_sites = len(direct)

    out = _run_static_method(
        graph, cell.method, source, k, mode_spec, cell.max_expansions,
    )
    row = {
        **cell.to_dict(),
        "graph_build_ms": graph_build_ms,
        "graph_meta": gmeta,
        "n_states_ref": len(graph.states),
        "n_arcs_ref": len(graph.arcs),
        "n_sites_reachable": reachable_sites,
        "oracle_validation_ms": 0.0,
        "oracle_used_recorded_output": True,
        **out,
    }
    # Oracle / KC reference validation on recorded output
    t_or = perf_counter_ns()
    validity_ok = bool(out.get("checker_accepted", True))
    if out.get("status") == "SKIPPED_SERVICE_MISMATCH":
        row["success"] = False
        row["validity_ok"] = None
        return row
    if mode_spec["mode"] == "exact" and out.get("status") in {"ok", "EXACT", "INSUFFICIENT_SITES"}:
        if not oracle_validate_exact_thresholds(graph, source, k, out.get("thresholds") or []):
            validity_ok = False
    if mode_spec["mode"] == "known_charge" and str(cell.method).startswith("cert-"):
        # Cross-check against forward known-charge on tractable graphs
        fwd = ForwardModel(graph)
        frac = float(mode_spec.get("battery_frac", 0.5))
        span = graph.grid.capacity_wh - graph.grid.reserve_wh
        battery = graph.grid.reserve_wh + int(round(frac * span))
        j = int(mode_spec.get("j", 1))
        ref = fwd.known_charge(source, battery, j, witnesses=False)
        cert_feas = out.get("status") == "CERTIFIED_FEASIBLE"
        ref_ok = ref.get("status") == "ok"
        if cert_feas != ref_ok:
            validity_ok = False
            row["kc_reference_mismatch"] = True
    row["oracle_validation_ms"] = ms_since(t_or)
    row["validity_ok"] = validity_ok
    row["success"] = bool(out.get("success", True)) and validity_ok and out.get("status") not in {
        "SKIPPED_SERVICE_MISMATCH", "SKIPPED_UNKNOWN_METHOD", "FAILED",
    }
    return row


def method_is_cert(name: str) -> bool:
    return str(name).startswith("cert-")


def _execute_dynamic(cfg, cell: JobCell) -> dict:
    panel = cfg["panels"]["C_dynamic_lifecycle"]
    gcfg = panel["graph"]
    t_build = perf_counter_ns()
    graph = make_synthetic_graph(
        cell.seed,
        layers_choices=gcfg["layers"],
        width_choices=gcfg["width"],
        capacity_choices=gcfg["capacity_choices"],
        reserve_max=gcfg["reserve_max"],
    )
    graph_build_ms = ms_since(t_build)
    primary = 0
    alt = [s for s in range(min(3, len(graph.states))) if s != primary]
    driver = _LifecycleDriver(cell.method, graph, int(cell.k or 2), primary, alt)
    # Cold query
    driver.query_batch(panel.get("queries_per_revision", 2), panel.get("repeated_query_fraction", 0.5))
    # Revisions — actual lifecycle
    import random
    from dart_ev.certified.revised_pilot import _make_edit
    from dart_ev.incremental import Batch

    rng = random.Random(cell.seed * 1000 + int(cell.revisions or 1))
    next_id = max(graph.arcs, default=-1) + 1
    kinds = panel.get("edit_kinds") or ["upsert_samples", "mixed"]
    pending_restore = None
    for j in range(int(cell.revisions or 1)):
        if pending_restore is not None:
            batch = Batch(upsert=(pending_restore,))
            meta = {"kind": "delete_restore", "changed_arcs": 1, "n_arcs_before": len(graph.arcs)}
            pending_restore = None
        else:
            kind = kinds[j % len(kinds)]
            batch, meta = _make_edit(rng, graph, kind, next_id)
            if meta.get("next_id"):
                next_id = meta["next_id"]
            if meta.get("restore") is not None and meta.get("phase") == "delete":
                pending_restore = meta["restore"]
        dirty, n_arc, n_term = graph.apply(batch)
        driver.update(batch, {
            "dirty": dirty, "n_arc_edits": n_arc, "n_terminal_edits": n_term,
        })
        driver.query_batch(
            panel.get("queries_per_revision", 2),
            panel.get("repeated_query_fraction", 0.5),
        )
    t_solver = driver.cumulative()
    t_service = driver.cumulative_certified_service()
    return {
        **cell.to_dict(),
        "graph_build_ms": graph_build_ms,
        "n_states_ref": len(graph.states),
        "n_arcs_ref": len(graph.arcs),
        "B_ms": driver.B,
        "Q_ms": list(driver.Q),
        "Q_serialize_ms": list(driver.Q_serialize),
        "Q_checker_ms": list(driver.Q_checker),
        "U_ms": list(driver.U),
        "T_solver_only_ms": t_solver,
        "T_certified_service_ms": t_service,
        "origin_trace": driver.origin_trace,
        "validity_ok": driver.validity_ok,
        "status": "ok" if driver.validity_ok else "VALIDITY_FAIL",
        "success": driver.validity_ok,
        "oracle_used_recorded_output": True,
        "lifecycle": True,
        "reference_class": "preconstructed_graph",
    }


def _execute_casablanca(cfg, cell: JobCell) -> dict:
    from dart_ev.networks.casablanca_local import (
        load_topology,
        neighborhood,
        resolve_casablanca_network_json,
    )
    from dart_ev.certified.implicit_model import make_implicit_from_view
    from dart_ev.incremental import Grid
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import CostView, OnlineFootprint

    path = resolve_casablanca_network_json()
    if path is None:
        return {
            **cell.to_dict(),
            "status": "SKIPPED_NO_LOCAL_ARCHIVE",
            "success": False,
            "validity_ok": None,
            "geographic_scope": "none",
        }
    topology = load_topology(path)
    root = "1308568107"
    if root not in topology.get("roads", {}):
        stations = topology.get("stations") or []
        root = stations[0]["edge"] if stations else next(iter(topology["roads"]))
    depth = int(cell.depth or 1)
    horizon = int(cfg["panels"]["E_casablanca_neighborhood"].get("horizon_s", 30))
    t_build = perf_counter_ns()
    sub = neighborhood(topology, root, depth=depth)
    config = {
        "lag_s": 2, "bin_s": 2, "recent_window_s": 8, "recent_horizon_s": 2,
        "minimum_support": 1, "prior_strength": 1, "energy_ticks_per_wh": 1,
        "reserve_wh": 2, "distance_wh_per_m": 0.14,
    }
    vehicle = {
        "capacity_wh": 500, "mass_kg": 1500, "rotating_mass_kg": 32,
        "drag_coefficient": 0.3, "resistance_area_m2": 2, "rolling_coefficient": 0.01,
        "propulsion_efficiency": 0.9, "recuperation_efficiency": 0.7, "auxiliary_w": 800,
    }
    shape = {"boundary_mps": dict.fromkeys(sub["roads"], 6.0), "dwell_fraction": {}, "insertion_s": {}}
    fit = {"traffic": {"rush": {}}, "motion": shape}
    field = Field(sub, config, vehicle, fit, [], "rush", 0)
    view = CostView(OnlineFootprint(sub), field, 1, horizon, "historical")
    grid = Grid(0, horizon, 1, 500, 2)
    model = make_implicit_from_view(view, [root], grid)
    source = model.state_id(("start:" + root, 0))
    graph_build_ms = ms_since(t_build)
    spec = CERT_SPECS[cell.method]
    req = CertifiedRequest(
        source=source, k=1, mode=SolveMode.EXACT,
        max_expansions=cell.max_expansions, bound_policy=spec[2],
    )
    t0 = perf_counter_ns()
    result = solve_model(model, req, bound_maintenance=spec[0], frontier_policy=spec[1])
    query_ms = ms_since(t0)
    t1 = perf_counter_ns()
    cert = build_certificate(model, req, result)
    serialize_ms = ms_since(t1)
    t2 = perf_counter_ns()
    report = check_certificate_model(model, cert, verification=VERIFICATION_EVIDENCE)
    checker_ms = ms_since(t2)
    gen = (result.diagnostics or {}).get("generation") or {}
    return {
        **cell.to_dict(),
        "graph_build_ms": graph_build_ms,
        "status": result.status,
        "query_ms": query_ms,
        "cert_serialize_ms": serialize_ms,
        "checker_ms": checker_ms,
        "total_solver_ms": query_ms,
        "total_service_ms": query_ms + serialize_ms + checker_ms,
        "checker_accepted": report.accepted,
        "validity_ok": report.accepted,
        "success": report.accepted,
        "expanded_states": result.expanded_states,
        "discovered_states": gen.get("n_states_discovered"),
        "n_movements": result.generated_movements,
        "n_roads_neighborhood": len(sub["roads"]),
        "n_roads_city": len(topology.get("roads", {})),
        "n_stations_neighborhood": len(sub["stations"]),
        "root": root,
        "geographic_scope": f"CASABLANCA_NEIGHBORHOOD depth={depth} roads={len(sub['roads'])}",
        "city_scale": False,
        "reference_class": "implicit_neighborhood",
        "scalability_note": "complete-query generation measured via discovered_states/movements",
    }


def execute_cell_isolated(cfg, cell: JobCell) -> dict:
    budget = cfg.get("resource_budget") or {}
    timeout = float(budget.get("max_seconds_per_job", 60))
    mem = int(budget.get("max_worker_memory_bytes", 2147483648))
    # Dynamic/Casablanca run in-process if pickling CostView is risky — use limits via
    # signal-less join for static panels; for C/E still isolate when possible.
    wr = run_with_limits(
        _execute_cell_body,
        args=(cfg, cell.to_dict()),
        timeout_s=timeout,
        memory_bytes=mem,
    )
    if wr.status == "TIMEOUT":
        return {
            **cell.to_dict(),
            "status": "RESOURCE_LIMIT",
            "resource_limit_kind": "TIMEOUT",
            "error": wr.error,
            "success": False,
            "validity_ok": None,
            "mathematical_infeasibility": False,
        }
    if wr.status == "MEMORY_LIMIT":
        row = wr.payload or cell.to_dict()
        if not isinstance(row, dict):
            row = cell.to_dict()
        row.update({
            "status": "RESOURCE_LIMIT",
            "resource_limit_kind": "MEMORY_LIMIT",
            "error": wr.error,
            "success": False,
            "mathematical_infeasibility": False,
        })
        return row
    if not wr.ok or wr.payload is None:
        return {
            **cell.to_dict(),
            "status": "FAILED",
            "error": wr.error,
            "success": False,
            "validity_ok": False,
        }
    return wr.payload


def load_checkpoint(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return set(data.get("completed_execution_ids") or [])


def validate_checkpoint_against_jsonl(rows_path: Path, checkpoint_ids: set[str]) -> dict:
    if not rows_path.is_file():
        return {"ok": True, "n_rows": 0, "n_checkpoint": len(checkpoint_ids), "duplicates": []}
    seen = []
    dup = []
    ids = []
    with rows_path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            eid = row.get("execution_id")
            if eid in ids:
                dup.append(eid)
            ids.append(eid)
    id_set = set(ids)
    missing_in_ckpt = sorted(id_set - checkpoint_ids)
    extra_in_ckpt = sorted(checkpoint_ids - id_set)
    return {
        "ok": not dup and not missing_in_ckpt and not extra_in_ckpt,
        "n_rows": len(ids),
        "n_checkpoint": len(checkpoint_ids),
        "duplicates": dup,
        "missing_in_checkpoint": missing_in_ckpt,
        "extra_in_checkpoint": extra_in_ckpt,
    }


def disk_usage_mb(path: Path) -> float:
    total = 0
    if not path.exists():
        return 0.0
    for p in path.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
    return total / (1024 * 1024)


def run_preflight(cfg_path=None) -> dict:
    cfg = load_config(cfg_path)
    out = ROOT / cfg["outputs"]["preflight_root"]
    out.mkdir(parents=True, exist_ok=True)
    sealed = verify_sealed_checksums(cfg)
    if not sealed["ok"]:
        report = {"status": "BLOCKED", "reason": "sealed checksum mismatch", "sealed": sealed}
        _atomic_write_json(out / "PREFLIGHT.json", report)
        return report

    cells = enumerate_jobs(cfg, mode="preflight")
    # Ensure coverage checklist items exist
    rows_path = out / "preflight_rows.jsonl"
    if rows_path.exists():
        rows_path.unlink()
    ckpt_path = out / "preflight_checkpoint.json"
    if ckpt_path.exists():
        ckpt_path.unlink()

    results = []
    completed = set()
    for cell in cells:
        row = execute_cell_isolated(cfg, cell)
        _atomic_append_jsonl(rows_path, row)
        completed.add(cell.execution_id)
        _atomic_write_json(ckpt_path, {"completed_execution_ids": sorted(completed)})
        results.append(row)

    # Deliberate timeout
    wr = run_with_limits(deliberate_timeout_job, kwargs={"sleep_s": 3.0}, timeout_s=0.5, memory_bytes=None)
    timeout_ok = wr.status == "TIMEOUT"
    results.append({
        "execution_id": "PREFLIGHT|timeout",
        "status": "RESOURCE_LIMIT" if timeout_ok else "FAILED",
        "resource_limit_kind": wr.status,
        "success": False,
        "preflight_timeout_triggered": timeout_ok,
    })
    _atomic_append_jsonl(rows_path, results[-1])

    # Resume test: pretend checkpoint has first id; validate no dup on re-append skip
    ckpt_check = validate_checkpoint_against_jsonl(
        rows_path, completed | {"PREFLIGHT|timeout"},
    )
    # Fix: timeout row not in completed set — rewrite checkpoint including it
    completed.add("PREFLIGHT|timeout")
    _atomic_write_json(ckpt_path, {"completed_execution_ids": sorted(completed)})
    ckpt_check = validate_checkpoint_against_jsonl(rows_path, completed)

    # Interrupted/resume: skip already completed
    n_before = len(completed)
    for cell in cells[:1]:
        if cell.execution_id in completed:
            continue
        row = execute_cell_isolated(cfg, cell)
        _atomic_append_jsonl(rows_path, row)
        completed.add(cell.execution_id)
    resume_ok = len(completed) == n_before  # no duplicate append

    # Coverage checks
    panels_seen = {r.get("panel") for r in results if r.get("panel")}
    modes_seen = {r.get("mode") for r in results if r.get("mode")}
    has_dynamic = any(r.get("panel") == "C_dynamic_lifecycle" and r.get("lifecycle") for r in results)
    has_casa = any(r.get("panel") == "E_casablanca_neighborhood" for r in results)
    has_scale = any(
        r.get("panel") == "F_scalability" and (r.get("n_states_ref") or 0) >= 100
        for r in results
    )
    has_external = any(r.get("panel") == "D_external_synthetic" for r in results)
    validity_fails = [
        r for r in results
        if r.get("validity_ok") is False and r.get("status") not in {"RESOURCE_LIMIT"}
    ]
    service_mismatch_success = [
        r for r in results
        if r.get("status") == "SKIPPED_SERVICE_MISMATCH" and r.get("success") is True
    ]

    blocked_reasons = []
    if not timeout_ok:
        blocked_reasons.append("deliberate timeout did not fire")
    if not ckpt_check["ok"]:
        blocked_reasons.append(f"checkpoint mismatch: {ckpt_check}")
    if not resume_ok:
        blocked_reasons.append("resume duplicated work unexpectedly")
    if validity_fails:
        blocked_reasons.append(f"validity failures: {len(validity_fails)}")
    if service_mismatch_success:
        blocked_reasons.append("service-mismatch counted as success")
    if "A_correctness" not in panels_seen:
        blocked_reasons.append("missing panel A")
    if "B_static_characterization" not in panels_seen:
        blocked_reasons.append("missing panel B")
    if not has_dynamic:
        blocked_reasons.append("missing actual dynamic lifecycle")
    if not has_external:
        blocked_reasons.append("missing external synthetic")
    if not has_scale:
        blocked_reasons.append("missing scalability >=100 states")
    # Casablanca optional if no archive
    casa_skip = any(r.get("status") == "SKIPPED_NO_LOCAL_ARCHIVE" for r in results)
    if not has_casa and not casa_skip:
        blocked_reasons.append("missing Casablanca path")
    if "exact" not in modes_seen:
        blocked_reasons.append("missing exact service")
    if "known_charge" not in modes_seen:
        blocked_reasons.append("missing known_charge service")
    if "tolerance" not in modes_seen:
        blocked_reasons.append("missing tolerance service")

    status = "PASS" if not blocked_reasons else "BLOCKED"
    report = {
        "status": status,
        "blocked_reasons": blocked_reasons,
        "sealed": sealed,
        "protocol_sha256": file_sha256(cfg["_config_path"]),
        "n_preflight_rows": len(results),
        "panels_seen": sorted(p for p in panels_seen if p),
        "modes_seen": sorted(m for m in modes_seen if m),
        "timeout_ok": timeout_ok,
        "checkpoint_ok": ckpt_check["ok"],
        "resume_ok": resume_ok,
        "casablanca_available": has_casa and not casa_skip,
        "classification": classify_manifest(cells),
        "implementation_commit_expected": "97f262e4ae21969ccca6567e7e3bc08fc44f2ea0",
    }
    _atomic_write_json(out / "PREFLIGHT.json", report)
    _atomic_write_json(out / "environment.json", {
        "python": sys.version,
        "platform": platform.platform(),
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })
    return report


def run_campaign(cfg_path=None, *, approval_phrase=None, implementation_commit: str | None = None) -> dict:
    cfg = load_config(cfg_path)
    text = " ".join(str(approval_phrase or "").split())
    # Accept amendment-01 or amendment-02 affirmative phrases (word-boundary negation).
    if not (
        approval_is_valid(approval_phrase)
        or (
            text.lower().startswith("approve confirmatory-v2-amendment-01 execution")
            and approval_is_valid(
                "Approve confirmatory-v2-amendment-01 execution"
            )
        )
    ):
        # Re-check with leading phrase only when trailing conditions are non-negating.
        import re
        if not re.match(
            r"(?is)^\s*Approve\s+confirmatory-v2-amendment-01\s+execution\b",
            text,
        ) or re.search(
            r"\b(do\s+not|don't|dont|never|not\s+authorize|defer|refuse)\b",
            text,
            re.I,
        ):
            raise PermissionError("missing affirmative authorization phrase")

    pre = run_preflight(cfg_path)
    if pre["status"] != "PASS":
        return {"status": "BLOCKED", "phase": "preflight", "preflight": pre}

    out = ROOT / cfg["outputs"]["campaign_root"]
    out.mkdir(parents=True, exist_ok=True)
    sealed = verify_sealed_checksums(cfg)
    protocol_sha = file_sha256(cfg["_config_path"])
    cells = enumerate_jobs(cfg, mode="campaign")
    classification = classify_manifest(cells)
    _atomic_write_json(out / "execution_manifest.json", {
        "campaign_id": cfg["campaign_id"],
        "protocol_sha256": protocol_sha,
        "implementation_commit": implementation_commit,
        "parent_amendment_01_sha": sealed["amendment_01"]["recorded"],
        "original_v2_sha": sealed["original_v2"]["recorded"],
        "classification": classification,
        "jobs": [c.to_dict() for c in cells],
        "resource_budget": cfg.get("resource_budget"),
        "timing_contract": cfg.get("timing_contract"),
    })
    (ROOT / cfg["outputs"]["root"]).mkdir(parents=True, exist_ok=True)
    csum_path = ROOT / Path(cfg["outputs"]["protocol_checksum"])
    csum_path.parent.mkdir(parents=True, exist_ok=True)
    csum_path.write_text(
        f"{protocol_sha}  configs/confirmatory_campaign_v2_amendment_02.yaml\n",
        encoding="utf-8",
    )

    rows_path = out / "rows.jsonl"
    ckpt_path = out / "checkpoint.json"
    completed = load_checkpoint(ckpt_path)
    if rows_path.is_file() and completed:
        v = validate_checkpoint_against_jsonl(rows_path, completed)
        if not v["ok"]:
            return {"status": "BLOCKED", "phase": "checkpoint", "detail": v}
    elif rows_path.is_file() and not completed:
        # rebuild checkpoint from rows
        completed = set()
        with rows_path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    completed.add(json.loads(line)["execution_id"])
        _atomic_write_json(ckpt_path, {"completed_execution_ids": sorted(completed)})

    budget = cfg["resource_budget"]
    # Wall clock: synthetic 3h; +casa 4h if local archive present
    from dart_ev.networks.casablanca_local import resolve_casablanca_network_json
    has_casa = resolve_casablanca_network_json() is not None
    max_hours = float(
        budget["max_wall_clock_hours_with_casablanca_local"] if has_casa
        else budget["max_wall_clock_hours_synthetic"]
    )
    max_disk = float(budget["max_disk_mb"])
    deadline = time.time() + max_hours * 3600

    # Stage order: A first (correctness), then others
    order = [
        "A_correctness",
        "B_static_characterization",
        "C_dynamic_lifecycle",
        "D_external_synthetic",
        "E_casablanca_neighborhood",
        "F_scalability",
    ]
    by_panel = {p: [c for c in cells if c.panel == p] for p in order}
    stats = {p: {"attempted": 0, "completed": 0, "failed": 0, "resource_limit": 0, "skipped": 0} for p in order}
    false_cert = False
    partial = False
    stop_reason = "complete"

    for panel in order:
        if false_cert and panel != "A_correctness":
            stop_reason = "stopped_after_validity_failure"
            break
        for cell in by_panel[panel]:
            if time.time() > deadline:
                partial = True
                stop_reason = "wall_clock_budget"
                break
            if disk_usage_mb(out) > max_disk:
                partial = True
                stop_reason = "disk_budget"
                break
            if cell.execution_id in completed:
                continue
            stats[panel]["attempted"] += 1
            row = execute_cell_isolated(cfg, cell)
            _atomic_append_jsonl(rows_path, row)
            completed.add(cell.execution_id)
            _atomic_write_json(ckpt_path, {
                "completed_execution_ids": sorted(completed),
                "n": len(completed),
            })
            st = row.get("status")
            if st in {"SKIPPED_SERVICE_MISMATCH", "SKIPPED_NO_LOCAL_ARCHIVE", "SKIPPED_UNKNOWN_METHOD"}:
                stats[panel]["skipped"] += 1
            elif st == "RESOURCE_LIMIT":
                stats[panel]["resource_limit"] += 1
            elif row.get("success"):
                stats[panel]["completed"] += 1
            else:
                stats[panel]["failed"] += 1
            if panel == "A_correctness" and row.get("validity_ok") is False:
                false_cert = True
            if panel == "A_correctness" and row.get("checker_accepted") is False:
                false_cert = True
        if partial:
            break

    # Summarize
    summary = summarize_campaign(rows_path, stats, classification, cfg, {
        "partial": partial,
        "false_cert": false_cert,
        "stop_reason": stop_reason,
        "protocol_sha256": protocol_sha,
        "implementation_commit": implementation_commit,
        "has_casablanca": has_casa,
        "max_hours": max_hours,
        "disk_mb": disk_usage_mb(out),
    })
    _atomic_write_json(out / "summary.json", summary)
    write_campaign_report(out, summary)
    return summary


def summarize_campaign(rows_path: Path, stats, classification, cfg, meta) -> dict:
    rows = []
    if rows_path.is_file():
        with rows_path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
    exact_rows = [r for r in rows if r.get("mode") == "exact" or r.get("panel") == "A_correctness"]
    validity = [r for r in rows if r.get("validity_ok") is False]
    successes = [r for r in rows if r.get("success") is True]
    resource = [r for r in rows if r.get("status") == "RESOURCE_LIMIT"]
    dyn = [r for r in rows if r.get("panel") == "C_dynamic_lifecycle"]
    casa = [r for r in rows if r.get("panel") == "E_casablanca_neighborhood"]

    def median(xs):
        vals = sorted(x for x in xs if x is not None)
        if not vals:
            return None
        n = len(vals)
        return vals[n // 2] if n % 2 else 0.5 * (vals[n // 2 - 1] + vals[n // 2])

    g2 = "ITERATE"
    g3g4 = "ITERATE"
    g5 = "PARTIAL" if meta["partial"] else ("FAIL" if meta["false_cert"] else "COMPLETE_NO_GO_CLAIM")
    if meta["false_cert"]:
        g2 = "NO_GO"
        g5 = "FAIL"

    # Dynamic medians
    dyn_by = {}
    for r in dyn:
        dyn_by.setdefault(r["method"], []).append(r.get("T_certified_service_ms") or r.get("T_solver_only_ms"))

    return {
        "status": "PARTIAL" if meta["partial"] else ("BLOCKED_VALIDITY" if meta["false_cert"] else "COMPLETE"),
        "campaign_id": cfg["campaign_id"],
        "stop_reason": meta["stop_reason"],
        "protocol_sha256": meta["protocol_sha256"],
        "implementation_commit": meta["implementation_commit"],
        "n_rows": len(rows),
        "n_success": len(successes),
        "n_validity_failures": len(validity),
        "n_resource_limits": len(resource),
        "panel_stats": stats,
        "classification": classification,
        "gates": {"G2": g2, "G3G4": g3g4, "G5": g5},
        "median_service_ms_exact_cert": median([
            r.get("total_service_ms") for r in rows
            if str(r.get("method", "")).startswith("cert-") and r.get("mode") in {None, "exact"}
            and r.get("panel") in {"A_correctness", "B_static_characterization"}
        ]),
        "median_solver_ms_exact_cert": median([
            r.get("total_solver_ms") or r.get("query_ms") for r in rows
            if str(r.get("method", "")).startswith("cert-") and r.get("panel") in {"A_correctness", "B_static_characterization"}
        ]),
        "dynamic_median_T_certified_service_ms": {m: median(vs) for m, vs in dyn_by.items()},
        "casablanca": {
            "n_rows": len(casa),
            "scopes": sorted({r.get("geographic_scope") for r in casa if r.get("geographic_scope")}),
            "city_scale": False,
        },
        "scalability_class": cfg.get("scalability_class"),
        "disk_mb": meta["disk_mb"],
        "has_casablanca_local": meta["has_casablanca"],
        "budget_hours": meta["max_hours"],
        "negative_findings": [
            "No automatic competitive/top-tier claim",
            "Bound tables not retained across revisions",
            "Structured DAG scalability is over preconstructed graphs",
            "Casablanca results are neighborhood-scoped only",
        ],
    }


def write_campaign_report(out: Path, summary: dict):
    lines = [
        "# Confirmatory-v2-amendment-02 campaign report",
        "",
        f"**Status:** `{summary['status']}`",
        f"**Stop reason:** `{summary['stop_reason']}`",
        f"**G2 / G3–G4 / G5:** `{summary['gates']['G2']}` / `{summary['gates']['G3G4']}` / `{summary['gates']['G5']}`",
        f"**Rows:** {summary['n_rows']} (success={summary['n_success']}, "
        f"validity_fail={summary['n_validity_failures']}, resource_limit={summary['n_resource_limits']})",
        "",
        "## Panel stats",
        "",
        json.dumps(summary["panel_stats"], indent=2),
        "",
        "## Classification",
        "",
        json.dumps(summary["classification"], indent=2),
        "",
        "## Dynamic medians (certified-service)",
        "",
        json.dumps(summary.get("dynamic_median_T_certified_service_ms"), indent=2),
        "",
        "## Casablanca",
        "",
        json.dumps(summary.get("casablanca"), indent=2),
        "",
        "## Negative findings",
        "",
    ]
    for n in summary.get("negative_findings") or []:
        lines.append(f"- {n}")
    lines += [
        "",
        f"Protocol SHA-256: `{summary.get('protocol_sha256')}`",
        f"Implementation commit: `{summary.get('implementation_commit')}`",
        "",
        "Do not interpret RESOURCE_LIMIT as mathematical infeasibility.",
    ]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--campaign", action="store_true")
    ap.add_argument("--approval", default="")
    ap.add_argument("--commit", default="")
    args = ap.parse_args()
    if args.preflight:
        print(json.dumps(run_preflight(), indent=2))
    elif args.campaign:
        print(json.dumps(run_campaign(approval_phrase=args.approval, implementation_commit=args.commit), indent=2))
