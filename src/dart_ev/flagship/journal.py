"""Journal validation entry point: audit, smoke, freeze, run, render, verify."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def cmd_audit(offline: bool, study: str):
    if study == "validation_v2":
        from dart_ev.flagship.journal_audit import audit_offline
        from dart_ev.flagship.v2_audit import audit_v1_offline
        from dart_ev.flagship.io_lf import write_lf_json
        historical = audit_offline()
        v1 = audit_v1_offline()
        out = ROOT / "results/flagship/validation_v2"
        write_lf_json(out / "v1_offline_audit.json", v1)
        live = None
        if not offline:
            from dart_ev.flagship.mixed_digest_audit_v2 import audit_mixed_fresh
            live = audit_mixed_fresh()
            write_lf_json(out / "mixed_digest_audit.json", live)
        status_ok = historical["status"] == "PASS" and v1["status"] == "PASS" and (live is None or live["status"] == "PASS")
        print(json.dumps({
            "historical": historical["status"],
            "v1": v1["status"],
            "mixed": None if live is None else live["status"],
            "v1_errors": v1["errors"][:8],
        }, indent=2))
        return 0 if status_ok else 1

    from dart_ev.flagship.journal_audit import audit_offline
    report = audit_offline()
    out = ROOT / "results/flagship/validation_v1/offline_audit"
    out.mkdir(parents=True, exist_ok=True)
    (out / "audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    live = None
    if not offline:
        from dart_ev.flagship.mixed_digest_audit import audit_mixed_traces
        live = audit_mixed_traces()
        (out / "mixed_digest_audit.json").write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"offline": report["status"], "errors": report["errors"][:12],
                      "mixed": None if live is None else live["status"]}, indent=2))
    return 0 if report["status"] == "PASS" and (live is None or live["status"] == "PASS") else 1


def cmd_smoke(study: str):
    if study == "final_audit":
        from dart_ev.flagship.final_timing import smoke_corrected
        payload = smoke_corrected()
        print(json.dumps({"agree": payload["agree"], "n": payload["n"], "errors": payload["errors"]}, indent=2))
        return 0 if payload["agree"] else 1
    if study == "validation_v2":
        from dart_ev.flagship.validation_v2 import smoke
        payload = smoke()
        print(json.dumps({"agree": payload["agree"], "n": len(payload["rows"])}, indent=2))
        return 0 if payload["agree"] else 1
    from dart_ev.flagship.validation_campaign import smoke
    payload = smoke()
    print(json.dumps({"agree": payload["agree"], "n": len(payload["rows"])}, indent=2))
    return 0 if payload["agree"] else 1


def cmd_freeze(study: str):
    if study == "validation_v2":
        from dart_ev.flagship.validation_v2 import freeze_study
        frozen = freeze_study()
        print(json.dumps({"n_jobs": frozen["manifest"]["n_jobs"],
                          "protocol_sha256": frozen["manifest"]["protocol_sha256"]}, indent=2))
        return 0
    from dart_ev.flagship.validation_campaign import freeze_study
    frozen = freeze_study()
    print(json.dumps({"n_jobs": frozen["manifest"]["n_jobs"],
                      "protocol_sha256": frozen["manifest"]["protocol_sha256"]}, indent=2))
    return 0


def cmd_run(resume: bool, run_id: str | None, study: str):
    if study == "final_audit":
        from dart_ev.flagship.final_timing import run_corrected
        summary = run_corrected(resume=resume, run_id=run_id or "run_corrected_timing")
        print(json.dumps({
            "run_id": summary.get("run_id"),
            "status": summary.get("status"),
            "n_ok": summary.get("n_ok"),
            "n_rows": summary.get("n_rows"),
            "primary": summary.get("primary_mixed_cached_demand_over_cached_topk"),
        }, indent=2))
        return 0 if summary.get("status") == "OK" and not summary.get("fail_closed") else 1
    if study == "validation_v2":
        from dart_ev.flagship.validation_v2 import run_study
        summary = run_study(resume=resume, run_id=run_id or "run_validation_v2")
        print(json.dumps({
            "run_id": summary.get("run_id"),
            "status": summary.get("status"),
            "n_ok": summary.get("n_ok"),
            "n_rows": summary.get("n_rows"),
            "primary": summary.get("primary_mixed_cached_demand_over_cached_topk"),
        }, indent=2))
        return 0 if summary.get("status") == "OK" and not summary.get("fail_closed") else 1
    from dart_ev.flagship.validation_campaign import run_study
    summary = run_study(resume=resume, run_id=run_id)
    print(json.dumps({"run_id": summary.get("run_id"), "status": summary.get("status"),
                      "n_ok": summary.get("n_ok"), "n_rows": summary.get("n_rows"),
                      "family_stats": summary.get("family_stats")}, indent=2))
    return 0 if summary.get("status") == "OK" and not summary.get("fail_closed") else 1


def cmd_render(run_id: str | None, study: str, root: str | None = None):
    if study == "final_audit":
        from dart_ev.flagship.figure_collection import render_collection
        result = render_collection(run_id=run_id or "run_corrected_timing", root=root)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "PASS" else 1
    if study == "validation_v2":
        from dart_ev.flagship.journal_render_v2 import render
        result = render(run_id=run_id or "run_validation_v2")
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "PASS" else 1
    from dart_ev.flagship.journal_render import render
    run_path = None
    root = ROOT / "results/flagship/validation_v1"
    if run_id:
        run_path = root / run_id
    else:
        runs = sorted([p for p in root.glob("run_*") if (p / "summary.json").is_file()])
        run_path = runs[-1] if runs else None
    result = render(prospective_run=run_path)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


def cmd_verify(study: str, run_id: str | None = None, root: str | None = None):
    if study in {"validation_v2", "final_audit"}:
        from dart_ev.flagship.final_verify import verify_study
        report = verify_study(study, run_id, root=root, require_collection=(study == "final_audit"))
        print(json.dumps(report, indent=2, default=str))
        return 0 if report["status"] == "PASS" else 1

    from dart_ev.flagship.journal_audit import audit_offline
    from dart_ev.flagship.journal_render import ASSETS, _png_info
    from dart_ev.flagship.v2_audit import audit_v1_offline
    report = audit_offline()
    errors = list(report["errors"])
    v1 = audit_v1_offline()
    if v1["status"] != "PASS":
        errors.extend(v1["errors"][:8])
    fig = ASSETS / "figures"
    tab = ASSETS / "tables"
    expected_png = [
        "F01_exact_repair.png", "F02_label_compression.png", "F03_paired_performance.png",
        "F04_effective_updates.png", "F05_amortization.png", "F06_outage_premium.png",
    ]
    for name in expected_png:
        path = fig / name
        if not path.is_file():
            errors.append(f"missing {name}")
        else:
            info = _png_info(path)
            if info["width"] < 2000:
                errors.append(f"narrow PNG {name}: {info['width']}")
    expected_tab = [
        "T00_asset_index.md", "T01_design_and_coverage.md", "T02_lifecycle.md",
        "T03_correctness.md", "T04_work_and_memory.md", "T05_accessibility.md",
    ]
    for name in expected_tab:
        path = tab / name
        if not path.is_file():
            errors.append(f"missing {name}")
        else:
            text = path.read_text(encoding="utf-8")
            if "![" in text:
                errors.append(f"image in table {name}")
    if ASSETS.exists():
        for path in ASSETS.rglob("*"):
            if path.is_file() and path.suffix.lower() not in {".png", ".md"}:
                errors.append(f"forbidden asset type {path}")
    print(json.dumps({"status": "PASS" if not errors else "FAIL", "errors": errors[:20]}, indent=2))
    return 0 if not errors else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dart_ev.flagship.journal")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_audit = sub.add_parser("audit")
    p_audit.add_argument("--offline", action="store_true")
    p_audit.add_argument("--study", default="validation_v2")
    p_smoke = sub.add_parser("smoke")
    p_smoke.add_argument("--study", default="validation_v2")
    sub.add_parser("cache")
    sub.add_parser("audit-network")
    p_fr = sub.add_parser("freeze")
    p_fr.add_argument("--study", default="validation_v2")
    p_run = sub.add_parser("run")
    p_run.add_argument("--study", default="validation_v2")
    p_run.add_argument("--resume", action="store_true")
    p_run.add_argument("--run-id", default=None)
    p_ren = sub.add_parser("render")
    p_ren.add_argument("--offline", action="store_true")
    p_ren.add_argument("--study", default="validation_v2")
    p_ren.add_argument("--run-id", default=None)
    p_ren.add_argument("--root", default=None)
    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--offline", action="store_true")
    p_ver.add_argument("--study", default="validation_v2")
    p_ver.add_argument("--run-id", default=None)
    p_ver.add_argument("--root", default=None)
    sub.add_parser("freeze-cases")
    sub.add_parser("certificates")
    sub.add_parser("rank-coverage")
    args = parser.parse_args(argv)
    if args.cmd == "audit":
        return cmd_audit(args.offline, args.study)
    if args.cmd == "smoke":
        return cmd_smoke(args.study)
    if args.cmd == "cache":
        from dart_ev.flagship.validation_v2 import cache_capacity_replay
        payload = cache_capacity_replay()
        print(json.dumps({"status": payload["status"], "n": len(payload["rows"]),
                          "simulated": payload["simulated"], "informative": payload["informative"]}, indent=2))
        return 0 if payload["status"] == "OK" else 1
    if args.cmd == "audit-network":
        from dart_ev.flagship.real_network_audit_v2 import audit_subset_v2
        payload = audit_subset_v2()
        print(json.dumps({"status": payload["status"], "n": payload["n_records"],
                          "mismatches": len(payload["mismatches"])}, indent=2))
        return 0 if payload["status"] == "PASS" else 1
    if args.cmd == "freeze":
        return cmd_freeze(args.study)
    if args.cmd == "run":
        return cmd_run(args.resume, args.run_id, args.study)
    if args.cmd == "render":
        return cmd_render(args.run_id, args.study, getattr(args, "root", None))
    if args.cmd == "verify":
        return cmd_verify(args.study, args.run_id, args.root)
    if args.cmd == "freeze-cases":
        from dart_ev.flagship.final_service import freeze_service_cases
        payload = freeze_service_cases()
        print(json.dumps({"status": payload["status"], "cases": len(payload["cases"]),
                          "expected": payload["expected_primary_origin_phases"]}, indent=2))
        return 0
    if args.cmd == "certificates":
        from dart_ev.flagship.final_service import run_service_audit, run_ten_site_sensitivity
        from dart_ev.flagship.final_service import replay_b00_timeline
        audit = run_service_audit()
        ten = run_ten_site_sensitivity()
        timeline = replay_b00_timeline()
        print(json.dumps({"service": audit["status"], "n": audit["n_records"],
                          "ten_site": ten["status"], "ten_rows": ten["n_rows"],
                          "timeline_rows": len(timeline["rows"])}, indent=2))
        return 0 if audit["status"] == "PASS" and ten["status"] == "PASS" else 1
    if args.cmd == "rank-coverage":
        from dart_ev.flagship.final_service import replay_rank_coverage
        payload = replay_rank_coverage()
        print(json.dumps({"status": payload["status"], "n": payload["n_origin_phases"],
                          "cold": payload["cold_block_origin"]}, indent=2))
        return 0 if payload["status"] == "PASS" else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
