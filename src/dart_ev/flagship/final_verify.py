"""Fail-closed verification and rendering inputs for journal and final-audit studies."""

from __future__ import annotations

import json
import math
from pathlib import Path

from dart_ev.flagship.io_lf import sha256_file
from dart_ev.flagship.journal_audit import audit_offline
from dart_ev.flagship.journal_render import _png_info
from dart_ev.flagship.v2_audit import audit_v1_offline, verify_campaign_rows
from dart_ev.flagship.validation_v2 import (
    CFG_DIR as V2_CFG,
    METHODS,
    _methods_for_trace,
    _revisions,
    analyze_rows as analyze_v2_rows,
)
from dart_ev.flagship.final_timing import RATIO_ATOL, analyze_corrected

ROOT = Path(__file__).resolve().parents[3]
V2_RUN = ROOT / "results" / "flagship" / "validation_v2" / "run_validation_v2"
FINAL_ROOT = ROOT / "results" / "flagship" / "final_audit"
COLLECTION = ROOT / "paper" / "flagship" / "figure_collection"
V2_ASSETS = ROOT / "paper" / "flagship" / "journal_assets_v2"

FIGURE_IDS = [
    "F01_mixed_primary.png",
    "F02_matched_local.png",
    "F03_local_contrast.png",
    "F04_absolute_times.png",
    "F05_fastest_rival.png",
    "F06_cache_by_backend.png",
    "F07_local_prefixes.png",
    "F08_mixed_prefixes.png",
    "F09_time_components.png",
    "F10_graph_and_answers.png",
    "F11_repair_work.png",
    "F12_reconciliation.png",
    "F13_cache_capacity.png",
    "F14_request_timeline.png",
    "F15_robustness.png",
    "F16_repeat_variation.png",
    "F17_memory.png",
    "F18_rank_coverage.png",
    "F19_inventory_sensitivity.png",
    "F20_label_compression.png",
    "F21_outage_premiums.png",
    "F22_accessibility_status.png",
    "F23_charge_thresholds.png",
    "F24_exact_repair_example.png",
]
SHEETS = [
    "preview/sheet_01.png",
    "preview/sheet_02.png",
    "preview/sheet_03.png",
    "preview/sheet_04.png",
]
TABLES = [
    "T00_gallery.md",
    "T01_design_and_coverage.md",
    "T02_lifecycle.md",
    "T03_ratios_and_blocks.md",
    "T04_independent_checks.md",
    "T05_cache_and_work.md",
    "T06_rank_coverage.md",
    "T07_accessibility.md",
    "T08_robustness.md",
    "T09_timing_scope.md",
    "T10_catalog.md",
]


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_rows(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _close(a, b, tol=RATIO_ATOL):
    if a is None or b is None:
        return a is b
    return math.isfinite(float(a)) and math.isfinite(float(b)) and abs(float(a) - float(b)) <= tol


def _compare_summary(stored, recomputed, keys):
    errors = []
    for key in keys:
        left = stored.get(key)
        right = recomputed.get(key)
        if isinstance(right, dict) and "median" in right:
            if not isinstance(left, dict) or not _close(left.get("median"), right.get("median")):
                errors.append(f"summary mismatch {key}")
            if left and (left.get("wins"), left.get("losses"), left.get("ties"), left.get("n")) != (
                right.get("wins"), right.get("losses"), right.get("ties"), right.get("n")
            ):
                errors.append(f"summary counts {key}")
        elif isinstance(right, dict) and "values" in right:
            if not isinstance(left, dict) or not _close(left.get("median"), right.get("median")):
                errors.append(f"summary mismatch {key}")
        elif left != right and key in {"status", "n_rows", "n_ok"}:
            errors.append(f"summary field {key}: {left} != {right}")
    return errors


def _design_checks(rows, manifest, traces, provenance=None):
    errors = []
    jobs = manifest["jobs"]
    expected = {(j["trace_id"], j["method"], int(j["timing_repeat"])) for j in jobs}
    if len(expected) != len(jobs):
        errors.append("manifest jobs are not unique")
    trace_map = {t["trace_id"]: t for t in traces}
    blocks = sorted({t["block_id"] for t in traces})
    families = {"local_low", "local_high", "mixed"}
    if len(traces) != len(blocks) * 3:
        errors.append("trace Cartesian design incomplete")
    for block in blocks:
        fams = {t["family"] for t in traces if t["block_id"] == block}
        if fams != families:
            errors.append(f"block {block} families {sorted(fams)}")
    for row in rows:
        if row.get("status") != "ok":
            continue
        trace = trace_map.get(row.get("trace_id"))
        if trace is None:
            errors.append(f"unknown trace {row.get('trace_id')}")
            continue
        if list(row.get("origins") or []) != list(trace["origins"]):
            errors.append(f"origin mismatch {row['trace_id']} {row['method']}")
        if row.get("seed") not in (None, trace.get("seed")) and row.get("seed") != trace.get("seed"):
            errors.append(f"seed mismatch {row['trace_id']}")
        if row.get("units") not in (None, "milliseconds"):
            errors.append(f"units {row['trace_id']}")
    if provenance:
        if provenance.get("protocol_sha256") and provenance.get("protocol_sha256") != manifest.get("protocol_sha256"):
            if provenance.get("inputs", {}).get("protocol_sha256") != manifest.get("protocol_sha256"):
                errors.append("provenance protocol hash")
    return errors


def verify_v2_run(run_id: str = "run_validation_v2", root: Path | None = None):
    root = root or ROOT
    run_dir = root / "results" / "flagship" / "validation_v2" / run_id
    errors = []
    if run_id != "run_validation_v2" and not (run_dir / "rows.jsonl").is_file():
        return {"status": "FAIL", "errors": [f"wrong or missing run {run_id}"]}
    for name in ("rows.jsonl", "summary.json", "provenance.json"):
        if not (run_dir / name).is_file():
            errors.append(f"missing {name}")
    if errors:
        return {"status": "FAIL", "errors": errors, "run_id": run_id}
    manifest = _read_json(root / "configs/flagship/validation_v2/manifest.json")
    traces = _read_json(root / "configs/flagship/validation_v2/traces.json")["traces"]
    rows = _read_rows(run_dir / "rows.jsonl")
    stored = _read_json(run_dir / "summary.json")
    provenance = _read_json(run_dir / "provenance.json")
    if provenance.get("run_id") != run_id:
        errors.append("provenance run_id mismatch")
    recomputed = analyze_v2_rows(rows, jobs=manifest["jobs"], traces=traces)
    errors.extend(_design_checks(rows, manifest, traces, provenance))
    if recomputed.get("verify", {}).get("status") != "VERIFIED":
        errors.extend((recomputed.get("verify") or {}).get("errors") or ["v2 verify failed"])
    errors.extend(_compare_summary(stored, recomputed, [
        "status", "n_rows", "n_ok",
        "primary_mixed_cached_demand_over_cached_topk",
        "mechanism_log_ratio_change",
    ]))
    if stored.get("status") == "OK" and recomputed.get("status") != "OK":
        errors.append("stored summary OK but recomputation failed")
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "run_id": run_id,
        "recomputed": {
            "status": recomputed.get("status"),
            "n_ok": recomputed.get("n_ok"),
            "primary": recomputed.get("primary_mixed_cached_demand_over_cached_topk"),
            "mechanism": recomputed.get("mechanism_log_ratio_change"),
        },
    }


def verify_corrected_run(run_id: str, root: Path | None = None):
    root = root or ROOT
    run_dir = root / "results" / "flagship" / "final_audit" / run_id
    errors = []
    for name in ("rows.jsonl", "summary.json", "provenance.json"):
        if not (run_dir / name).is_file():
            errors.append(f"missing {name}")
    if errors:
        return {"status": "FAIL", "errors": errors, "run_id": run_id}
    manifest = _read_json(root / "configs/flagship/validation_v2/manifest.json")
    traces = _read_json(root / "configs/flagship/validation_v2/traces.json")["traces"]
    rows = _read_rows(run_dir / "rows.jsonl")
    stored = _read_json(run_dir / "summary.json")
    provenance = _read_json(run_dir / "provenance.json")
    if provenance.get("run_id") != run_id:
        errors.append("provenance run_id mismatch")
    if provenance.get("frozen_workload") != "configs/flagship/validation_v2":
        errors.append("corrected run is not bound to the frozen v2 workload")
    recomputed = analyze_corrected(rows, jobs=manifest["jobs"], traces=traces)
    errors.extend(_design_checks(rows, manifest, traces, provenance))
    if recomputed.get("verify", {}).get("status") != "VERIFIED":
        errors.extend((recomputed.get("verify") or {}).get("errors") or ["corrected verify failed"])
    if len(rows) != len(manifest["jobs"]):
        errors.append(f"row count {len(rows)} != {len(manifest['jobs'])}")
    errors.extend(_compare_summary(stored, recomputed, [
        "status", "n_rows", "n_ok",
        "primary_mixed_cached_demand_over_cached_topk",
        "mechanism_log_ratio_change",
    ]))
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors[:40],
        "run_id": run_id,
        "recomputed_status": recomputed.get("status"),
        "n_ok": recomputed.get("n_ok"),
        "primary": recomputed.get("primary_mixed_cached_demand_over_cached_topk"),
        "mechanism": recomputed.get("mechanism_log_ratio_change"),
    }


def verify_certificates(root: Path | None = None):
    root = root or ROOT
    errors = []
    cases_path = root / "configs/flagship/final_audit/service_cases.json"
    audit_path = root / "results/flagship/final_audit/v2_service_audit.json"
    ten_path = root / "results/flagship/final_audit/ten_site_sensitivity.json"
    if not cases_path.is_file():
        return {"status": "FAIL", "errors": ["missing frozen service case list"]}
    cases = _read_json(cases_path)
    expected_ids = [c["case_id"] for c in cases["cases"]]
    expected_n = cases["expected_primary_origin_phases"]
    if not audit_path.is_file():
        errors.append("missing v2 service audit")
    else:
        audit = _read_json(audit_path)
        observed_ids = sorted({r["case_id"] for r in audit.get("records") or []})
        if observed_ids != sorted(expected_ids):
            missing = sorted(set(expected_ids) - set(observed_ids))
            errors.append(f"missing certificate cases {missing[:8]}")
        if audit.get("n_records") != expected_n:
            errors.append(f"certificate records {audit.get('n_records')} != {expected_n}")
        if audit.get("status") != "PASS":
            errors.append("service audit status is not PASS")
        if audit.get("mismatches"):
            errors.append("service audit has mismatches")
    if ten_path.is_file():
        ten = _read_json(ten_path)
        if ten.get("n_rows") != ten.get("expected_rows"):
            errors.append("ten-site coverage incomplete")
        if ten.get("status") != "PASS":
            errors.append("ten-site sensitivity failed")
    else:
        errors.append("missing ten-site sensitivity")
    return {"status": "PASS" if not errors else "FAIL", "errors": errors, "expected_cases": expected_ids}


def _check_collection(root: Path, run_id: str | None = None):
    errors = []
    base = root / "paper" / "flagship" / "figure_collection"
    if not base.is_dir():
        return ["missing figure collection"]
    for path in base.rglob("*"):
        if path.is_file() and path.suffix.lower() not in {".png", ".md"}:
            errors.append(f"forbidden asset type {path.relative_to(base)}")
    for name in FIGURE_IDS:
        path = base / "figures" / name
        if not path.is_file():
            errors.append(f"missing {name}")
            continue
        info = _png_info(path)
        if info["width"] < 2000:
            errors.append(f"narrow PNG {name}: {info['width']}")
        if info["bytes"] < 2000:
            errors.append(f"small PNG {name}")
    for name in SHEETS:
        path = base / name
        if not path.is_file():
            errors.append(f"missing {name}")
        else:
            info = _png_info(path)
            if info["width"] < 2000:
                errors.append(f"narrow sheet {name}")
    checksum_path = root / "results/flagship/final_audit/collection_checksums.json"
    recorded = _read_json(checksum_path) if checksum_path.is_file() else None
    if recorded is None:
        errors.append("missing collection checksums")
    for name in TABLES:
        path = base / "tables" / name
        if not path.is_file():
            errors.append(f"missing {name}")
            continue
        text = path.read_text(encoding="utf-8")
        if "|" not in text or "![" in text and name != "T00_gallery.md":
            errors.append(f"invalid table {name}")
        if name == "T00_gallery.md":
            for line in text.splitlines():
                if "](" in line and ".png)" in line:
                    rel = line.split("](")[1].split(")")[0]
                    target = (path.parent / rel).resolve()
                    if not target.is_file():
                        errors.append(f"broken gallery link {rel}")
        if recorded:
            digest = sha256_file(path)
            key = f"tables/{name}"
            if recorded.get("tables", {}).get(key) != digest:
                errors.append(f"table checksum mismatch {name}")
    if recorded:
        for name in FIGURE_IDS:
            path = base / "figures" / name
            if path.is_file() and recorded.get("figures", {}).get(name) != sha256_file(path):
                errors.append(f"png checksum mismatch {name}")
        for name in SHEETS:
            path = base / name
            key = name if name.startswith("preview/") else f"preview/{Path(name).name}"
            if path.is_file() and recorded.get("preview", {}).get(key) != sha256_file(path):
                errors.append(f"sheet checksum mismatch {name}")
        ratios = base / "tables" / "T03_ratios_and_blocks.md"
        run_dir = root / "results/flagship/final_audit" / (run_id or "run_corrected_timing")
        if ratios.is_file() and (run_dir / "rows.jsonl").is_file():
            text = ratios.read_text(encoding="utf-8")
            manifest = _read_json(root / "configs/flagship/validation_v2/manifest.json")
            traces = _read_json(root / "configs/flagship/validation_v2/traces.json")["traces"]
            rows = _read_rows(run_dir / "rows.jsonl")
            recomputed = analyze_corrected(rows, jobs=manifest["jobs"], traces=traces)
            median = recomputed["primary_mixed_cached_demand_over_cached_topk"]["median"]
            shown = f"{median:.4f}"
            if shown not in text:
                errors.append("T03 mixed median does not match recomputed rows")
    catalog = base / "tables" / "T10_catalog.md"
    if catalog.is_file():
        text = catalog.read_text(encoding="utf-8")
        if "PASS" in text and "literal" in text.lower():
            errors.append("catalog contains a literal PASS claim")
    return errors


def verify_study(study: str, run_id: str | None, root: Path | None = None, *, require_collection: bool = True):
    root = Path(root) if root else ROOT
    errors = []
    historical = audit_offline()
    v1 = audit_v1_offline()
    if historical["status"] != "PASS":
        errors.append("historical audit failed")
    if v1["status"] != "PASS":
        errors.extend(v1["errors"][:8])
    details = {"historical": historical["status"], "v1": v1["status"]}
    if study == "validation_v2":
        v2 = verify_v2_run(run_id or "run_validation_v2", root=root)
        details["v2"] = v2
        if v2["status"] != "PASS":
            errors.extend(v2["errors"][:12])
        assets = root / "paper" / "flagship" / "journal_assets_v2"
        for name in [
            "F01_exact_repair.png", "F02_label_compression.png", "F03_paired_performance.png",
            "F04_effective_updates.png", "F05_amortization.png", "F06_outage_premium.png",
        ]:
            if not (assets / "figures" / name).is_file():
                errors.append(f"missing {name}")
    elif study == "final_audit":
        if not run_id:
            errors.append("final_audit verify requires --run-id")
        else:
            corrected = verify_corrected_run(run_id, root=root)
            details["corrected"] = corrected
            if corrected["status"] != "PASS":
                errors.extend(corrected["errors"][:12])
        cert = verify_certificates(root=root)
        details["certificates"] = cert
        if cert["status"] != "PASS":
            errors.extend(cert["errors"][:12])
        if require_collection:
            errors.extend(_check_collection(root, run_id=run_id))
    else:
        errors.append(f"unknown study {study}")
    return {"status": "PASS" if not errors else "FAIL", "errors": errors[:40], "details": details, "study": study, "run_id": run_id}
