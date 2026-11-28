"""DART-EV Stage 1 command-line interface."""
from __future__ import annotations

import argparse
import sys

from dart_ev.util.logging_utils import setup_logging


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dart_ev", description="DART-EV Stage 1 CLI")
    sub = p.add_subparsers(dest="command", required=True)

    data = sub.add_parser("data", help="Data acquisition and audit")
    data_sub = data.add_subparsers(dest="data_cmd", required=True)
    df = data_sub.add_parser("fetch", help="Download / organize datasets")
    df.add_argument("--force", action="store_true")
    da = data_sub.add_parser("audit", help="Run data audits")
    da.add_argument("--force", action="store_true")

    sim = sub.add_parser("simulate", help="Run SUMO scenarios")
    sim.add_argument("--all", action="store_true", help="Run all five scenarios")
    sim.add_argument("--scenario", action="append", default=[])
    sim.add_argument("--force", action="store_true")

    energy = sub.add_parser("energy", help="Energy probes and validation")
    en_sub = energy.add_subparsers(dest="energy_cmd", required=True)
    ep = en_sub.add_parser("probe", help="Run electric SUMO probes")
    ep.add_argument("--force", action="store_true")
    ev = en_sub.add_parser("validate", help="Validate surrogate vs probes")
    ev.add_argument("--force", action="store_true")

    pilot = sub.add_parser("pilot", help="Frozen pilot")
    pi_sub = pilot.add_subparsers(dest="pilot_cmd", required=True)
    pf = pi_sub.add_parser("freeze", help="Freeze protocol hash")
    pf.add_argument("--force", action="store_true")
    pr = pi_sub.add_parser("run", help="Run pilot comparisons")
    pr.add_argument("--force", action="store_true")
    ps = pi_sub.add_parser("sample", help="Resample OD pairs only")
    ps.add_argument("--force", action="store_true")
    prep = pi_sub.add_parser("replay", help="Independent replay validation")
    prep.add_argument("--force", action="store_true")

    rep = sub.add_parser("report", help="Generate reports from artifacts")
    rep.add_argument("--force", action="store_true")

    s2 = sub.add_parser("stage2", help="Stage 2 corrective experiments")
    s2_sub = s2.add_subparsers(dest="stage2_cmd", required=True)
    s2p = s2_sub.add_parser("pilot", help="Run corrected Stage 2 pilot")
    s2p.add_argument("--force", action="store_true")
    s2p.add_argument("--smoke", type=int, default=None, help="Limit to N development ODs")
    s2r = s2_sub.add_parser("replay", help="Independent key-based replay")
    s2r.add_argument("--force", action="store_true")
    s2g = s2_sub.add_parser("gates", help="Compute corrected G1-G6 v2")
    s2g.add_argument("--force", action="store_true")

    s3 = sub.add_parser("stage3", help="Stage 3 accessibility experiments")
    s3_sub = s3.add_subparsers(dest="stage3_cmd", required=True)
    s3r = s3_sub.add_parser("run", help="Run primary accessibility cohort")
    s3r.add_argument("--force", action="store_true")
    s3r.add_argument("--smoke", type=int, default=None)
    s3t = s3_sub.add_parser("test-rcsp", help="Run RCSP vs enumeration battery")
    s3t.add_argument("--n", type=int, default=100)
    s3s = s3_sub.add_parser("sensitivities", help="Bounded SOC/margin/age sensitivities")
    s3s.add_argument("--force", action="store_true")
    s3s.add_argument("--n-dest", type=int, default=10)
    s3p = s3_sub.add_parser("paired-probes", help="Paired cross-regime energy probe panel")
    s3p.add_argument("--force", action="store_true")
    s3p.add_argument("--n", type=int, default=12)
    s3f = s3_sub.add_parser("figures", help="Generate Stage 3 figures")
    s3f.add_argument("--force", action="store_true")
    s3w = s3_sub.add_parser("workbook-tti", help="Reconstruct day-sheet TTI audit")
    s3w.add_argument("--force", action="store_true")

    s4 = sub.add_parser("stage4", help="Stage 4 confirmatory validation")
    s4_sub = s4.add_subparsers(dest="stage4_cmd", required=True)
    s4f = s4_sub.add_parser("freeze", help="Freeze protocol and overlap audit")
    s4f.add_argument("--force", action="store_true")
    s4d = s4_sub.add_parser("drainage", help="Run drainage-horizon SUMO edgeData")
    s4d.add_argument("--force", action="store_true")
    s4d.add_argument("--scenario", action="append", default=[])
    s4r = s4_sub.add_parser("run", help="Corrected development or holdout cohort")
    s4r.add_argument("--force", action="store_true")
    s4r.add_argument("--smoke", type=int, default=None)
    s4r.add_argument(
        "--cohort",
        default="development",
        choices=["development", "temporal_holdout", "spatial_holdout", "joint_holdout"],
    )
    s4p = s4_sub.add_parser("probes", help="Matched B1/B3 SUMO policy probes")
    s4p.add_argument("--force", action="store_true")
    s4p.add_argument("--panel", default="development")
    s4u = s4_sub.add_parser("unseal-holdouts", help="Unseal holdouts after development decision")
    s4u.add_argument(
        "--force",
        action="store_true",
        help="Override Gate C guard (documented emergency only)",
    )
    s4g = s4_sub.add_parser("gates", help="Recompute gates from development artifacts")
    s4g.add_argument("--force", action="store_true")
    s4x = s4_sub.add_parser("figures", help="Generate Stage 4 figures")
    s4x.add_argument("--force", action="store_true")
    s4s = s4_sub.add_parser("sensitivities", help="Bounded SOC/margin/age/aux/CCS sensitivities")
    s4s.add_argument("--force", action="store_true")
    s4s.add_argument("--n-dest", type=int, default=12)
    s4e = s4_sub.add_parser("extreme-probes", help="Diagnostic probes for Stage3 extremes")
    s4e.add_argument("--force", action="store_true")
    s4e.add_argument("--n", type=int, default=6)
    s4c = s4_sub.add_parser("clean-check", help="Isolated import/CLI smoke for clean clone")

    s5 = sub.add_parser("stage5", help="Stage 5 measurement-validation campaign")
    s5_sub = s5.add_subparsers(dest="stage5_cmd", required=True)
    s5f = s5_sub.add_parser("freeze", help="Freeze protocol and planned cases")
    s5f.add_argument("--force", action="store_true")
    s5t = s5_sub.add_parser("train-f5", help="Build F5 historical travel-time field")
    s5t.add_argument("--force", action="store_true")
    s5b = s5_sub.add_parser("backgrounds", help="Run seeded background SUMO simulations")
    s5b.add_argument("--phase", required=True, choices=["training", "calibration", "primary_test", "spatial_test", "diagnostic"])
    s5b.add_argument("--seeds", nargs="+", type=int, required=True)
    s5b.add_argument("--scenario", default=None)
    s5b.add_argument("--force", action="store_true")
    s5c = s5_sub.add_parser("calibrate-f6", help="Grid-search F6 on calibration labels")
    s5c.add_argument("--force", action="store_true")
    s5p = s5_sub.add_parser("plan-routes", help="Policy routing and pre-probe predictions")
    s5p.add_argument("--phase", required=True, choices=["calibration", "primary_test", "spatial_test"])
    s5p.add_argument("--force", action="store_true")
    s5p.add_argument("--smoke", type=int, default=None)
    s5pr = s5_sub.add_parser("probes", help="SUMO microscopic probes for a phase")
    s5pr.add_argument("--phase", required=True, choices=["calibration", "primary_test", "spatial_test"])
    s5pr.add_argument("--force", action="store_true")
    s5pr.add_argument("--smoke", action="store_true")
    s5rc = s5_sub.add_parser("run-campaign", help="Plan routes + probes (checkpointed)")
    s5rc.add_argument("--phase", required=True, choices=["calibration", "primary_test", "spatial_test"])
    s5rc.add_argument("--force", action="store_true")
    s5rc.add_argument("--plan-only", action="store_true")
    s5rc.add_argument("--probes-only", action="store_true")
    s5rc.add_argument("--smoke", type=int, default=None)
    s5rc.add_argument("--br", action="store_true", help="Include BR on frozen primary subset when F6 locked")
    s5g = s5_sub.add_parser("gates", help="Stage 5 validation gates (config-driven)")
    s5g.add_argument("--force", action="store_true")
    s5a = s5_sub.add_parser("analyze", help="Estimator validation reports and analysis tables")
    s5a.add_argument("--force", action="store_true")
    s5x = s5_sub.add_parser("figures", help="Stage 5 figure manifest")
    s5x.add_argument("--force", action="store_true")
    s5h = s5_sub.add_parser("historical-audit", help="Reproduce corrected Stage 4 historical audit")
    s5h.add_argument("--force", action="store_true")
    s5soc = s5_sub.add_parser("critical-soc", help="Critical SOC thresholds (§4.4)")
    s5soc.add_argument("--force", action="store_true")
    s5soc.add_argument("--seed", type=int, default=20261201)
    s5snap = s5_sub.add_parser("snap-sensitivity", help="Site snap audit and T1/T2 sensitivity (§4.5)")
    s5snap.add_argument("--force", action="store_true")
    s5snap.add_argument("--seed", type=int, default=20261201)
    s51 = sub.add_parser("stage5-1", help="Stage 5.1 integrity correction and bounded integration")
    s51_sub = s51.add_subparsers(dest="stage51_cmd", required=True)
    s51_sub.add_parser("audit", help="Read-only source audit of historical Stage 5 evidence")
    integration = s51_sub.add_parser("integration", help="Run the authorized P1 validation panel")
    integration.add_argument("--attempt", required=True)
    integration.add_argument("--force", action="store_true", help="Run independently and retain the earlier attempt")
    return p


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    setup_logging()
    args = build_parser().parse_args(argv)

    if args.command == "data":
        if args.data_cmd == "fetch":
            from dart_ev.data.fetch import fetch_all

            fetch_all(force=args.force)
            return 0
        if args.data_cmd == "audit":
            from dart_ev.data.audit import run_data_audit

            run_data_audit(force=args.force)
            return 0

    if args.command == "simulate":
        from dart_ev.traffic.simulate import SCENARIOS, run_all_scenarios, run_scenario

        if args.all:
            run_all_scenarios(force=args.force)
        elif args.scenario:
            for s in args.scenario:
                run_scenario(s, force=args.force)
        else:
            run_all_scenarios(force=args.force)
        return 0

    if args.command == "energy":
        if args.energy_cmd == "probe":
            from dart_ev.energy.probes import run_energy_probes

            run_energy_probes(force=args.force)
            return 0
        if args.energy_cmd == "validate":
            from dart_ev.energy.validation import validate_surrogate

            validate_surrogate(force=args.force)
            return 0

    if args.command == "pilot":
        if args.pilot_cmd == "freeze":
            from dart_ev.pilot.protocol import freeze_protocol

            freeze_protocol(force=args.force)
            return 0
        if args.pilot_cmd == "sample":
            from dart_ev.pilot.sample import sample_od_pairs

            sample_od_pairs(force=args.force)
            return 0
        if args.pilot_cmd == "run":
            from dart_ev.pilot.run import run_pilot

            run_pilot(force=args.force)
            return 0
        if args.pilot_cmd == "replay":
            from dart_ev.pilot.replay import replay_pilot_outcomes

            replay_pilot_outcomes(force=args.force)
            return 0

    if args.command == "report":
        from dart_ev.pilot.report import generate_reports

        generate_reports(force=args.force)
        return 0

    if args.command == "stage2":
        if args.stage2_cmd == "pilot":
            from dart_ev.pilot.run_v2 import run_pilot_v2

            run_pilot_v2(force=args.force, smoke_n=args.smoke)
            return 0
        if args.stage2_cmd == "replay":
            from dart_ev.pilot.independent_replay import independent_replay_outcomes

            independent_replay_outcomes(force=args.force)
            return 0
        if args.stage2_cmd == "gates":
            from dart_ev.pilot.gates_v2 import compute_gates_v2
            from dart_ev.paths import project_root
            import json

            replay = None
            rp = project_root() / "results" / "stage2" / "independent_replay.json"
            if rp.is_file():
                replay = json.loads(rp.read_text(encoding="utf-8"))
            compute_gates_v2(
                project_root() / "results" / "stage2" / "pilot_outcomes.csv",
                independent_replay=replay,
                frontier_path=project_root() / "results" / "stage2" / "g6_frontier.csv",
                force=args.force,
            )
            return 0

    if args.command == "stage3":
        if args.stage3_cmd == "run":
            from dart_ev.accessibility.experiment import run_stage3_experiment

            run_stage3_experiment(force=args.force, smoke_n=args.smoke)
            return 0
        if args.stage3_cmd == "test-rcsp":
            from dart_ev.accessibility.rcsp_tests import run_random_rcsp_battery

            run_random_rcsp_battery(n=args.n)
            return 0
        if args.stage3_cmd == "sensitivities":
            from dart_ev.accessibility.sensitivities import run_stage3_sensitivities

            run_stage3_sensitivities(force=args.force, n_dest=args.n_dest)
            return 0
        if args.stage3_cmd == "paired-probes":
            from dart_ev.energy.paired_probes import run_paired_cross_regime_probes

            run_paired_cross_regime_probes(force=args.force, n_geometries=args.n)
            return 0
        if args.stage3_cmd == "figures":
            import runpy
            from dart_ev.paths import project_root

            runpy.run_path(str(project_root() / "scripts" / "stage3_make_figures.py"), run_name="__main__")
            return 0
        if args.stage3_cmd == "workbook-tti":
            from dart_ev.data.workbook_tti import run_workbook_tti_audit

            run_workbook_tti_audit(force=args.force)
            return 0

    if args.command == "stage4":
        if args.stage4_cmd == "freeze":
            from dart_ev.stage4.freeze import freeze_stage4

            freeze_stage4(force=args.force)
            return 0
        if args.stage4_cmd == "drainage":
            from dart_ev.stage4.drainage import run_all_drainage, run_drainage_scenario

            if args.scenario:
                for s in args.scenario:
                    run_drainage_scenario(s, force=args.force)
            else:
                run_all_drainage(force=args.force)
            return 0
        if args.stage4_cmd == "run":
            from dart_ev.stage4.experiment import run_stage4_experiment

            run_stage4_experiment(force=args.force, smoke_n=args.smoke, cohort=args.cohort)
            return 0
        if args.stage4_cmd == "probes":
            from dart_ev.stage4.probes import run_matched_policy_probes

            run_matched_policy_probes(force=args.force, panel=args.panel)
            return 0
        if args.stage4_cmd == "unseal-holdouts":
            import json

            from dart_ev.stage4.freeze import unseal_holdouts

            result = unseal_holdouts(override=getattr(args, "force", False))
            print(json.dumps(result, indent=2))
            return 1 if result.get("blocked") else 0
        if args.stage4_cmd == "gates":
            import json
            from pathlib import Path

            import pandas as pd
            import yaml

            from dart_ev.paths import project_root
            from dart_ev.stage4.gates import compute_stage4_gates
            from dart_ev.util.atomic_io import atomic_write_json

            root = project_root()
            cfg = yaml.safe_load((root / "configs" / "stage4.yaml").read_text(encoding="utf-8"))
            df = pd.read_csv(root / "results" / "stage4" / "development_cases.csv")
            verify = json.loads((root / "results" / "stage4" / "development_independent_verify.json").read_text(encoding="utf-8"))
            probe_p = root / "results" / "stage4" / "probes" / "development" / "probe_summary.json"
            probe = json.loads(probe_p.read_text(encoding="utf-8")) if probe_p.is_file() else None
            summary = compute_stage4_gates(
                df, cfg, elapsed=0.0, n_dest=int(df["dest_edge"].nunique()), verify=verify, cohort="development", probe_summary=probe
            )
            # Merge holdout if present
            hold = {}
            for name in ("temporal_holdout", "spatial_holdout", "joint_holdout"):
                sp = root / "results" / "stage4" / f"{name}_summary.json"
                if sp.is_file():
                    hold[name] = json.loads(sp.read_text(encoding="utf-8"))
            summary["holdout"] = hold
            # Final verdict
            v = summary["gate_V"]["passed"]
            p = summary["gate_P"]["passed"]
            c = summary["gate_C"]["passed"]
            m = summary["gate_M"].get("passed")
            h_ok = False
            if "temporal_holdout" in hold:
                h_ok = bool(hold["temporal_holdout"].get("gate_C", {}).get("passed"))
            if not v:
                final = "BLOCKED"
            elif p and c and m and h_ok:
                final = "GO-ANALYSIS-VALIDATED"
            elif p and c and m is True and not h_ok:
                final = "INCONCLUSIVE" if "temporal_holdout" not in hold else "DESCRIPTIVE-ONLY"
            elif p and not c:
                final = "DESCRIPTIVE-ONLY"
            elif p and c and m is None:
                final = "INCONCLUSIVE"
            else:
                final = "NO-GO"
            summary["final_verdict"] = final
            atomic_write_json(root / "reports" / "stage4" / "DECISION_GATES.json", summary)
            atomic_write_json(root / "results" / "stage4" / "decision_gates.json", summary)
            print(final)
            return 0
        if args.stage4_cmd == "figures":
            import runpy

            from dart_ev.paths import project_root

            runpy.run_path(str(project_root() / "scripts" / "stage4_make_figures.py"), run_name="__main__")
            return 0
        if args.stage4_cmd == "sensitivities":
            from dart_ev.stage4.sensitivities import run_stage4_sensitivities

            run_stage4_sensitivities(force=args.force, n_dest=args.n_dest)
            return 0
        if args.stage4_cmd == "extreme-probes":
            from dart_ev.stage4.extreme_probes import run_extreme_diagnostic_probes

            run_extreme_diagnostic_probes(force=args.force, n_cases=args.n)
            return 0
        if args.stage4_cmd == "clean-check":
            from dart_ev.stage4.clean_check import run_clean_check

            run_clean_check()
            return 0

    if args.command == "stage5":
        if args.stage5_cmd == "freeze":
            from dart_ev.stage5.freeze import freeze_stage5

            freeze_stage5(force=args.force)
            return 0
        if args.stage5_cmd == "train-f5":
            from dart_ev.stage5.f5_train import run_train_f5

            run_train_f5(force=args.force)
            return 0
        if args.stage5_cmd == "backgrounds":
            from dart_ev.stage5.backgrounds import run_background, run_phase_backgrounds

            if args.scenario:
                for s in args.seeds:
                    run_background(args.phase, s, args.scenario, force=args.force)
            else:
                run_phase_backgrounds(args.phase, args.seeds, force=args.force)
            return 0
        if args.stage5_cmd == "calibrate-f6":
            from dart_ev.stage5.f6_calibrate import run_calibrate_f6

            run_calibrate_f6(force=args.force)
            return 0
        if args.stage5_cmd == "plan-routes":
            import json

            from dart_ev.stage5.campaign import plan_routes

            smoke = args.smoke is not None
            print(json.dumps(plan_routes(args.phase, force=args.force, smoke_n=args.smoke, smoke=smoke), indent=2))
            return 0
        if args.stage5_cmd == "probes":
            import json

            from dart_ev.stage5.campaign import run_probes

            print(json.dumps(run_probes(args.phase, force=args.force, smoke=args.smoke), indent=2))
            return 0
        if args.stage5_cmd == "run-campaign":
            import json

            from dart_ev.stage5.campaign import run_campaign

            print(
                json.dumps(
                    run_campaign(
                        args.phase,
                        plan_only=args.plan_only,
                        probes_only=args.probes_only,
                        force=args.force,
                        smoke_n=args.smoke,
                        include_br=getattr(args, "br", False),
                    ),
                    indent=2,
                )
            )
            return 0
        if args.stage5_cmd == "gates":
            import json

            from dart_ev.stage5.gates_v5 import compute_gates_v5

            print(json.dumps(compute_gates_v5(force=args.force), indent=2))
            return 0
        if args.stage5_cmd == "analyze":
            import json

            from dart_ev.stage5.analyze import run_stage5_analysis

            print(json.dumps(run_stage5_analysis(force=args.force), indent=2))
            return 0
        if args.stage5_cmd == "figures":
            import json

            from dart_ev.stage5.figures import generate_stage5_figures

            print(json.dumps(generate_stage5_figures(force=args.force), indent=2))
            return 0
        if args.stage5_cmd == "historical-audit":
            from dart_ev.stage5.historical_audit import run_historical_audit

            run_historical_audit(force=args.force)
            return 0
        if args.stage5_cmd == "critical-soc":
            import json

            from dart_ev.stage5.critical_soc import run_critical_soc

            print(json.dumps(run_critical_soc(force=args.force, seed=args.seed), indent=2))
            return 0
        if args.stage5_cmd == "snap-sensitivity":
            import json

            from dart_ev.stage5.snap_sensitivity import run_snap_sensitivity

            print(json.dumps(run_snap_sensitivity(force=args.force, seed=args.seed), indent=2))
            return 0

    if args.command == "stage5-1":
        import json

        from dart_ev.paths import project_root
        from dart_ev.stage5_1.protocol import checked_protocol

        root = project_root()
        if args.stage51_cmd == "audit":
            from dart_ev.stage5_1.legacy_audit import audit_baseline

            config, _ = checked_protocol(root, "P0")
            result = audit_baseline(root, root / "results" / "stage5_1" / "audit", config)
            print(json.dumps({key: result[key] for key in ("seed_and_teleport", "interference", "soc", "statistics")}, indent=2))
            return 0

        from dart_ev.stage5_1.integration import run_integration

        config, protocol_hash = checked_protocol(root, "P1")
        result = run_integration(root, config, protocol_hash, attempt=args.attempt, force=args.force)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0 if result["status"] == "PASS_INTEGRITY" else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
