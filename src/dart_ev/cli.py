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

    return 1


if __name__ == "__main__":
    raise SystemExit(main())