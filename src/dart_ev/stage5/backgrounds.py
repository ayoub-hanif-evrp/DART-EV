"""Stage 5 background SUMO runs: drainage horizon, seeded replications, vehroute exit times."""
from __future__ import annotations

import json
import logging
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import project_root, sumo_binary
from dart_ev.traffic.simulate import (
    _parse_summary_steps,
    _parse_tripinfo_stats,
    _read_source_sumocfg,
    _resolve_source_path,
    _scenario_dir,
)
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file

logger = logging.getLogger(__name__)

DEV_SCENARIOS = ("normal", "rush_hour", "night")


def _cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage5.yaml").read_text(encoding="utf-8"))


def phase_out_dir(phase: str, seed: int, scenario: str) -> Path:
    d = project_root() / "results" / "stage5" / "simulations" / phase / f"seed_{seed}" / scenario
    d.mkdir(parents=True, exist_ok=True)
    return d


def _build_sumocfg(
    scen_dir: Path,
    name: str,
    out_dir: Path,
    *,
    end_s: int,
    edgedata_period: int,
    time_to_teleport: int | None,
) -> Path:
    src = _read_source_sumocfg(scen_dir, name)
    net_path = _resolve_source_path(scen_dir, src.get("net-file", "../network/casablanca_real.net.xml.gz"))
    rou_path = _resolve_source_path(scen_dir, src.get("route-files", f"../routes/{name}.rou.xml"))

    tripinfo = out_dir / f"{name}_tripinfo.xml"
    summary = out_dir / f"{name}_summary.xml"
    edgedata = out_dir / f"{name}_edgedata.xml"
    vehroute = out_dir / f"{name}_vehroutes.xml"
    additional = out_dir / f"{name}_additional.add.xml"
    stdout_log = out_dir / f"{name}_sumo_stdout.txt"
    stderr_log = out_dir / f"{name}_sumo_stderr.txt"

    add_root = ET.Element("additional")
    ET.SubElement(
        add_root,
        "edgeData",
        {
            "id": f"ed_{name}_s5",
            "file": edgedata.name,
            "freq": str(edgedata_period),
            "excludeEmpty": "false",
        },
    )
    ET.ElementTree(add_root).write(additional, encoding="UTF-8", xml_declaration=True)

    ttt = str(time_to_teleport) if time_to_teleport is not None else src.get("time-to-teleport", "300")

    cfg_path = out_dir / f"{name}_stage5.sumocfg"
    root = ET.Element("configuration")
    inp = ET.SubElement(root, "input")
    ET.SubElement(inp, "net-file", {"value": str(net_path)})
    ET.SubElement(inp, "route-files", {"value": str(rou_path)})
    ET.SubElement(inp, "additional-files", {"value": str(additional)})
    tm = ET.SubElement(root, "time")
    ET.SubElement(tm, "begin", {"value": src.get("begin", "0")})
    ET.SubElement(tm, "end", {"value": str(end_s)})
    ET.SubElement(tm, "step-length", {"value": src.get("step-length", "1")})
    proc = ET.SubElement(root, "processing")
    ET.SubElement(proc, "time-to-teleport", {"value": ttt})
    out = ET.SubElement(root, "output")
    ET.SubElement(out, "tripinfo-output", {"value": str(tripinfo)})
    ET.SubElement(out, "summary-output", {"value": str(summary)})
    ET.SubElement(out, "vehroute-output", {"value": str(vehroute)})
    ET.SubElement(out, "vehroute-output.exit-times", {"value": "true"})
    ET.SubElement(out, "vehroute-output.last-route", {"value": "true"})
    rep = ET.SubElement(root, "report")
    ET.SubElement(rep, "verbose", {"value": "false"})
    ET.SubElement(rep, "no-step-log", {"value": "true"})
    ET.SubElement(rep, "no-warnings", {"value": "true"})
    ET.ElementTree(root).write(cfg_path, encoding="UTF-8", xml_declaration=True)
    # touch log placeholders for audit
    stdout_log.write_text("", encoding="utf-8")
    stderr_log.write_text("", encoding="utf-8")
    return cfg_path


def run_background(
    phase: str,
    seed: int,
    scenario: str,
    *,
    force: bool = False,
    time_to_teleport: int | None = None,
    timeout_s: int = 14400,
) -> dict[str, Any]:
    cfg = _cfg()
    end_s = int(cfg["simulation"]["total_horizon_s"])
    period = int(cfg["simulation"]["bin_seconds"])
    if time_to_teleport is None:
        time_to_teleport = int(cfg["simulation"].get("time_to_teleport", 300))

    out_base = phase_out_dir(phase, seed, scenario)
    done = out_base / "run_summary.json"
    if done.is_file() and not force:
        return json.loads(done.read_text(encoding="utf-8"))

    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO not available", "phase": phase, "seed": seed, "scenario": scenario}

    scen_dir = _scenario_dir()
    derived = _build_sumocfg(
        scen_dir,
        scenario,
        out_base,
        end_s=end_s,
        edgedata_period=period,
        time_to_teleport=time_to_teleport,
    )
    tripinfo = out_base / f"{scenario}_tripinfo.xml"
    summary = out_base / f"{scenario}_summary.xml"
    edgedata = out_base / f"{scenario}_edgedata.xml"
    vehroute = out_base / f"{scenario}_vehroutes.xml"
    stdout_log = out_base / f"{scenario}_sumo_stdout.txt"
    stderr_log = out_base / f"{scenario}_sumo_stderr.txt"

    cmd = [
        str(sumo),
        "-c",
        str(derived),
        "--seed",
        str(int(seed)),
        "--threads",
        "1",
    ]
    logger.info("Stage5 background %s seed=%s scenario=%s end=%s", phase, seed, scenario, end_s)
    proc = subprocess.run(
        cmd,
        cwd=str(out_base),
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    stdout_log.write_text(proc.stdout or "", encoding="utf-8")
    stderr_log.write_text(proc.stderr or "", encoding="utf-8")

    edgedata_ok = edgedata.is_file() and edgedata.stat().st_size > 0
    vehroute_ok = vehroute.is_file() and vehroute.stat().st_size > 0
    if proc.returncode == 0 and not edgedata_ok:
        proc2 = subprocess.run(
            cmd + ["--edgedata-output", str(edgedata)],
            cwd=str(out_base),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        stdout_log.write_text((stdout_log.read_text(encoding="utf-8") + "\n" + (proc2.stdout or "")), encoding="utf-8")
        stderr_log.write_text((stderr_log.read_text(encoding="utf-8") + "\n" + (proc2.stderr or "")), encoding="utf-8")
        proc = proc2
        edgedata_ok = edgedata.is_file() and edgedata.stat().st_size > 0

    summary_stats = _parse_summary_steps(summary)
    trip_stats = _parse_tripinfo_stats(tripinfo)
    result: dict[str, Any] = {
        "status": "ok" if proc.returncode == 0 and edgedata_ok else "failed",
        "phase": phase,
        "seed": int(seed),
        "scenario": scenario,
        "configured_begin_s": 0,
        "configured_end_s": end_s,
        "source_horizon_s": int(cfg["simulation"]["source_horizon_s"]),
        "drainage_extra_s": int(cfg["simulation"]["drainage_extra_s"]),
        "bin_seconds": period,
        "time_to_teleport": time_to_teleport,
        "returncode": proc.returncode,
        "edgedata_ok": edgedata_ok,
        "vehroute_ok": vehroute_ok,
        "edgedata_sha256": sha256_file(edgedata) if edgedata.is_file() else None,
        "vehroute_sha256": sha256_file(vehroute) if vehroute.is_file() else None,
        "tripinfo_sha256": sha256_file(tripinfo) if tripinfo.is_file() else None,
        "summary_sha256": sha256_file(summary) if summary.is_file() else None,
        "summary_stats": summary_stats,
        "tripinfo_stats": trip_stats,
        "cmd": cmd,
        "note": "Fixed published demand routes; seed is SUMO RNG replication, not independent demand day.",
    }
    atomic_write_json(done, result)
    meta = {
        "configured_begin_s": 0,
        "configured_end_s": end_s,
        "bin_seconds": period,
        "persist_empty_bins": True,
        "seed": int(seed),
        "phase": phase,
        "scenario": scenario,
    }
    atomic_write_json(out_base / "horizon_meta.json", meta)
    return result


def run_phase_backgrounds(phase: str, seeds: list[int], *, force: bool = False) -> dict[str, Any]:
    rows = []
    for seed in seeds:
        for scenario in DEV_SCENARIOS:
            rows.append(run_background(phase, int(seed), scenario, force=force))
    out = {
        "phase": phase,
        "seeds": seeds,
        "scenarios": list(DEV_SCENARIOS),
        "n_ok": sum(1 for r in rows if r.get("status") == "ok"),
        "n_total": len(rows),
        "runs": rows,
    }
    atomic_write_json(project_root() / "results" / "stage5" / "simulations" / phase / "phase_summary.json", out)
    return out


def compare_seed_variation(phase: str, seed_a: int, seed_b: int, scenario: str = "normal") -> dict[str, Any]:
    """Check whether two seeds produce distinct traffic outputs on fixed demand."""
    a = phase_out_dir(phase, seed_a, scenario)
    b = phase_out_dir(phase, seed_b, scenario)
    ea, eb = a / f"{scenario}_edgedata.xml", b / f"{scenario}_edgedata.xml"
    if not ea.is_file() or not eb.is_file():
        return {"status": "blocked", "reason": "missing_edgedata"}
    ha, hb = sha256_file(ea), sha256_file(eb)
    return {
        "status": "ok",
        "scenario": scenario,
        "seed_a": seed_a,
        "seed_b": seed_b,
        "edgedata_identical": ha == hb,
        "sha_a": ha,
        "sha_b": hb,
        "interpretation": (
            "identical_replication_not_independent_demand"
            if ha == hb
            else "stochastic_variation_present_still_not_independent_demand_day"
        ),
    }


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("--phase", required=True, choices=["training", "calibration", "primary_test", "spatial_test", "diagnostic"])
    p.add_argument("--seeds", nargs="+", type=int, required=True)
    p.add_argument("--force", action="store_true")
    p.add_argument("--scenario", default=None, help="optional single scenario")
    args = p.parse_args()
    if args.scenario:
        for s in args.seeds:
            print(json.dumps(run_background(args.phase, s, args.scenario, force=args.force), indent=2))
    else:
        print(json.dumps(run_phase_backgrounds(args.phase, args.seeds, force=args.force), indent=2))
