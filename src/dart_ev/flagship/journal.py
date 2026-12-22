"""Journal validation entry point: audit, smoke, freeze, run, render, verify."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def cmd_audit(offline: bool):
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


def cmd_smoke():
    from dart_ev.flagship.validation_campaign import smoke
    payload = smoke()
    print(json.dumps({"agree": payload["agree"], "n": len(payload["rows"])}, indent=2))
    return 0 if payload["agree"] else 1


def cmd_freeze():
    from dart_ev.flagship.validation_campaign import freeze_study
    frozen = freeze_study()
    print(json.dumps({"n_jobs": frozen["manifest"]["n_jobs"],
                      "protocol_sha256": frozen["manifest"]["protocol_sha256"]}, indent=2))
    return 0


def cmd_run(resume: bool, run_id: str | None):
    from dart_ev.flagship.validation_campaign import run_study
    summary = run_study(resume=resume, run_id=run_id)
    print(json.dumps({"run_id": summary.get("run_id"), "status": summary.get("status"),
                      "n_ok": summary.get("n_ok"), "n_rows": summary.get("n_rows"),
                      "family_stats": summary.get("family_stats")}, indent=2))
    return 0 if summary.get("status") == "OK" and not summary.get("fail_closed") else 1


def cmd_render(run_id: str | None):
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


def cmd_verify():
    from dart_ev.flagship.journal_audit import audit_offline
    from dart_ev.flagship.journal_render import ASSETS, _png_info
    report = audit_offline()
    errors = list(report["errors"])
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
    # journal_assets must not contain forbidden types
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
    sub.add_parser("smoke")
    sub.add_parser("cache")
    sub.add_parser("audit-network")
    p_fr = sub.add_parser("freeze")
    p_fr.add_argument("--study", default="validation_v1")
    p_run = sub.add_parser("run")
    p_run.add_argument("--study", default="validation_v1")
    p_run.add_argument("--resume", action="store_true")
    p_run.add_argument("--run-id", default=None)
    p_ren = sub.add_parser("render")
    p_ren.add_argument("--offline", action="store_true")
    p_ren.add_argument("--run-id", default=None)
    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    if args.cmd == "audit":
        return cmd_audit(args.offline)
    if args.cmd == "smoke":
        return cmd_smoke()
    if args.cmd == "cache":
        from dart_ev.flagship.cache_sensitivity import run_cache_sensitivity
        payload = run_cache_sensitivity()
        print(json.dumps({"status": payload["status"], "n": len(payload["rows"])}, indent=2))
        return 0 if payload["status"] == "OK" else 1
    if args.cmd == "audit-network":
        from dart_ev.flagship.real_network_audit import audit_subset
        payload = audit_subset()
        print(json.dumps({"status": payload["status"], "n": payload["n_records"],
                          "mismatches": len(payload["mismatches"])}, indent=2))
        return 0 if payload["status"] == "PASS" else 1
    if args.cmd == "freeze":
        return cmd_freeze()
    if args.cmd == "run":
        return cmd_run(args.resume, args.run_id)
    if args.cmd == "render":
        return cmd_render(args.run_id)
    if args.cmd == "verify":
        return cmd_verify()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
