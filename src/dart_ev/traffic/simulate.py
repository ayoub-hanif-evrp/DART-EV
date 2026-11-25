"""Run all five Casablanca-SUMO scenarios; edgeData for development archetypes."""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import config_path, resolve_data_path, results_dir, sumo_binary
from dart_ev.util.atomic_io import atomic_write_json, write_success_marker

logger = logging.getLogger(__name__)

SCENARIOS = ["normal", "rush_hour", "night", "friday_prayer", "ramadan_iftar"]
DEVELOPMENT = {"normal", "rush_hour", "night"}


def _scenario_dir() -> Path:
    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    return resolve_data_path(cfg["paths"]["scenarios_dir"])


def _read_source_sumocfg(scen_dir: Path, name: str) -> dict[str, str]:
    cfg_path = scen_dir / f"{name}.sumocfg"
    root = ET.parse(cfg_path).getroot()
    out: dict[str, str] = {}

    def _val(path: str) -> str | None:
        el = root.find(f".//{path}")
        return el.attrib.get("value") if el is not None else None

    out["net-file"] = _val("input/net-file") or _val("net-file") or ""
    out["route-files"] = _val("input/route-files") or _val("route-files") or ""
    out["begin"] = _val("time/begin") or _val("begin") or "0"
    out["end"] = _val("time/end") or _val("end") or "3600"
    out["step-length"] = _val("time/step-length") or _val("step-length") or "1"
    out["time-to-teleport"] = _val("processing/time-to-teleport") or "300"
    return out


def _resolve_source_path(scen_dir: Path, rel: str) -> Path:
    """Resolve sumocfg-relative paths against the scenario directory itself."""
    p = Path(rel)
    if p.is_absolute():
        return p
    return (scen_dir / rel).resolve()


def _build_derived_sumocfg(
    scen_dir: Path,
    name: str,
    out_dir: Path,
    *,
    export_edgedata: bool,
    edgedata_period: int = 60,
) -> Path:
    src = _read_source_sumocfg(scen_dir, name)
    net_path = _resolve_source_path(scen_dir, src.get("net-file", "../network/casablanca_real.net.xml.gz"))
    rou_path = _resolve_source_path(scen_dir, src.get("route-files", f"../routes/{name}.rou.xml"))

    tripinfo = out_dir / f"{name}_tripinfo.xml"
    summary = out_dir / f"{name}_summary.xml"
    edgedata = out_dir / f"{name}_edgedata.xml"
    additional = out_dir / f"{name}_additional.add.xml"

    if export_edgedata:
        add_root = ET.Element("additional")
        ET.SubElement(
            add_root,
            "edgeData",
            {"id": f"ed_{name}", "file": edgedata.name, "freq": str(edgedata_period)},
        )
        ET.ElementTree(add_root).write(additional, encoding="UTF-8", xml_declaration=True)

    cfg_path = out_dir / f"{name}_derived.sumocfg"
    root = ET.Element("configuration")

    inp = ET.SubElement(root, "input")
    ET.SubElement(inp, "net-file", {"value": str(net_path)})
    ET.SubElement(inp, "route-files", {"value": str(rou_path)})
    if export_edgedata:
        ET.SubElement(inp, "additional-files", {"value": str(additional)})

    tm = ET.SubElement(root, "time")
    ET.SubElement(tm, "begin", {"value": src.get("begin", "0")})
    ET.SubElement(tm, "end", {"value": src.get("end", "3600")})
    ET.SubElement(tm, "step-length", {"value": src.get("step-length", "1")})

    proc = ET.SubElement(root, "processing")
    ET.SubElement(proc, "time-to-teleport", {"value": src.get("time-to-teleport", "300")})

    out = ET.SubElement(root, "output")
    ET.SubElement(out, "tripinfo-output", {"value": str(tripinfo)})
    ET.SubElement(out, "summary-output", {"value": str(summary)})

    rep = ET.SubElement(root, "report")
    ET.SubElement(rep, "verbose", {"value": "false"})
    ET.SubElement(rep, "no-step-log", {"value": "true"})
    ET.SubElement(rep, "no-warnings", {"value": "true"})

    ET.ElementTree(root).write(cfg_path, encoding="UTF-8", xml_declaration=True)
    return cfg_path


def _parse_summary_steps(summary_path: Path) -> dict[str, Any]:
    if not summary_path.is_file():
        return {"missing": True}
    root = ET.parse(summary_path).getroot()
    steps = root.findall("step")
    if not steps:
        return {"missing_steps": True}
    last = steps[-1].attrib
    teleports = max(int(float(s.attrib.get("teleports", 0))) for s in steps)
    collisions = max(int(float(s.attrib.get("collisions", 0))) for s in steps)
    return {
        "final_step": last,
        "inserted_final": int(float(last.get("inserted", 0))),
        "arrived_final": int(float(last.get("arrived", 0))),
        "ended_final": int(float(last.get("ended", 0))),
        "running_final": int(float(last.get("running", 0))),
        "waiting_final": int(float(last.get("waiting", 0))),
        "teleports_max": teleports,
        "collisions_max": collisions,
        "meanTravelTime_final": float(last.get("meanTravelTime", "nan")),
        "meanSpeed_final": float(last.get("meanSpeed", "nan")),
    }


def _parse_tripinfo_stats(tripinfo_path: Path) -> dict[str, Any]:
    if not tripinfo_path.is_file():
        return {"missing": True, "n_trips": 0}
    root = ET.parse(tripinfo_path).getroot()
    trips = root.findall("tripinfo")
    teleports = 0
    durations = []
    for t in trips:
        durations.append(float(t.attrib.get("duration", "nan")))
        if t.attrib.get("teleported") not in (None, "", "0", "false"):
            teleports += 1
    return {
        "n_trips": len(trips),
        "n_teleported_trips": teleports,
        "duration_mean": float(sum(durations) / len(durations)) if durations else None,
    }


def run_scenario(name: str, *, force: bool = False, export_edgedata: bool | None = None) -> dict[str, Any]:
    sumo = sumo_binary("sumo")
    if sumo is None:
        raise RuntimeError("SUMO binary not found; set SUMO_HOME")

    out_base = results_dir() / "simulations" / name
    out_base.mkdir(parents=True, exist_ok=True)
    done = out_base / "run_summary.json"
    if done.is_file() and not force:
        return json.loads(done.read_text(encoding="utf-8"))

    scen_dir = _scenario_dir()
    if not (scen_dir / f"{name}.sumocfg").is_file():
        raise FileNotFoundError(scen_dir / f"{name}.sumocfg")

    if export_edgedata is None:
        export_edgedata = name in DEVELOPMENT

    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    period = int(cfg.get("simulation", {}).get("primary_bin_seconds", 60))
    derived = _build_derived_sumocfg(scen_dir, name, out_base, export_edgedata=export_edgedata, edgedata_period=period)

    tripinfo = out_base / f"{name}_tripinfo.xml"
    summary = out_base / f"{name}_summary.xml"
    edgedata = out_base / f"{name}_edgedata.xml"

    cmd = [str(sumo), "-c", str(derived)]

    logger.info("Running SUMO scenario %s (derived config)", name)
    proc = subprocess.run(
        cmd,
        cwd=str(out_base),
        capture_output=True,
        text=True,
        timeout=7200,
        check=False,
    )
    used_cmd = cmd

    edgedata_ok = export_edgedata and edgedata.is_file() and edgedata.stat().st_size > 0
    # If the run succeeded but edgeData was empty, retry once with CLI --edgedata-output
    # (period is controlled by the additional file freq=; there is no --edgedata-output.period).
    if proc.returncode == 0 and export_edgedata and not edgedata_ok:
        cmd_fallback = [
            str(sumo),
            "-c",
            str(derived),
            "--edgedata-output",
            str(edgedata),
        ]
        logger.warning("edgeData missing after OK run; retrying with --edgedata-output for %s", name)
        proc = subprocess.run(cmd_fallback, cwd=str(out_base), capture_output=True, text=True, timeout=7200, check=False)
        used_cmd = cmd_fallback
        edgedata_ok = edgedata.is_file() and edgedata.stat().st_size > 0

    result: dict[str, Any] = {
        "scenario": name,
        "command": used_cmd,
        "derived_config": str(derived),
        "returncode": proc.returncode,
        "stdout_tail": (proc.stdout or "")[-4000:],
        "stderr_tail": (proc.stderr or "")[-4000:],
        "tripinfo": str(tripinfo),
        "summary": str(summary),
        "edgedata": str(edgedata) if export_edgedata else None,
        "edgedata_ok": edgedata_ok,
        "summary_stats": _parse_summary_steps(summary),
        "tripinfo_stats": _parse_tripinfo_stats(tripinfo),
        "official_summary": str(scen_dir.parent / "output" / f"{name}_summary.xml"),
    }
    off = scen_dir.parent / "output" / f"{name}_summary.xml"
    if off.is_file():
        result["official_summary_stats"] = _parse_summary_steps(off)

    if proc.returncode != 0:
        result["status"] = "failed"
        atomic_write_json(out_base / "run_failed.json", result)
        return result

    result["status"] = "ok"
    atomic_write_json(done, result)
    write_success_marker(done, {"scenario": name})
    return result


def run_all_scenarios(force: bool = False) -> dict[str, Any]:
    results = {name: run_scenario(name, force=force) for name in SCENARIOS}
    out = results_dir() / "simulations" / "all_scenarios.json"
    atomic_write_json(out, results)
    return results


def parse_edgedata_to_bins(edgedata_path: Path, bin_seconds: int = 60) -> dict[str, Any]:
    """Lightweight edgeData interval index for causal cost lookup."""
    if not edgedata_path.is_file():
        return {"status": "missing", "bins": {}}
    root = ET.parse(edgedata_path).getroot()
    bins: dict[int, dict[str, dict[str, float]]] = {}
    intervals = root.findall("interval")
    if not intervals:
        # edgeData file root may be data element with interval children
        intervals = root.findall(".//interval")
    for interval in intervals:
        begin = int(float(interval.attrib.get("begin", interval.attrib.get("start", 0))))
        bin_id = (begin // bin_seconds) * bin_seconds
        edge_map: dict[str, dict[str, float]] = {}
        for edge in interval.findall("edge"):
            eid = edge.attrib.get("id")
            if not eid:
                continue
            tt = edge.attrib.get("traveltime")
            speed = edge.attrib.get("speed")
            sampled = edge.attrib.get("sampledSeconds")
            entered = edge.attrib.get("entered")
            edge_map[eid] = {
                "traveltime": float(tt) if tt else float("nan"),
                "speed": float(speed) if speed else float("nan"),
                "sampledSeconds": float(sampled) if sampled else (float(entered) if entered else 0.0),
            }
        bins[bin_id] = edge_map
    return {"status": "ok", "bin_seconds": bin_seconds, "bins": bins}