"""Stage 4 drainage simulations: extend edgeData horizon without new demand after hour 1."""
from __future__ import annotations

import json
import logging
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import config_path, project_root, resolve_data_path, sumo_binary
from dart_ev.traffic.simulate import SCENARIOS, _parse_summary_steps, _parse_tripinfo_stats, _read_source_sumocfg, _resolve_source_path, _scenario_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file

logger = logging.getLogger(__name__)


def _stage4_cfg() -> dict[str, Any]:
    return yaml.safe_load((project_root() / "configs" / "stage4.yaml").read_text(encoding="utf-8"))


def sim_out_dir(scenario: str) -> Path:
    d = project_root() / "results" / "stage4" / "simulations" / scenario
    d.mkdir(parents=True, exist_ok=True)
    return d


def _build_drainage_sumocfg(
    scen_dir: Path,
    name: str,
    out_dir: Path,
    *,
    end_s: int,
    edgedata_period: int = 60,
) -> Path:
    src = _read_source_sumocfg(scen_dir, name)
    net_path = _resolve_source_path(scen_dir, src.get("net-file", "../network/casablanca_real.net.xml.gz"))
    rou_path = _resolve_source_path(scen_dir, src.get("route-files", f"../routes/{name}.rou.xml"))

    tripinfo = out_dir / f"{name}_tripinfo.xml"
    summary = out_dir / f"{name}_summary.xml"
    edgedata = out_dir / f"{name}_edgedata.xml"
    additional = out_dir / f"{name}_additional.add.xml"

    add_root = ET.Element("additional")
    ET.SubElement(
        add_root,
        "edgeData",
        {"id": f"ed_{name}_drain", "file": edgedata.name, "freq": str(edgedata_period)},
    )
    ET.ElementTree(add_root).write(additional, encoding="UTF-8", xml_declaration=True)

    cfg_path = out_dir / f"{name}_drainage.sumocfg"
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


def _compare_first_hour(stage1_edgedata: Path, stage4_edgedata: Path, bin_seconds: int = 60) -> dict[str, Any]:
    """Lightweight numerical check: count intervals and edges with begin < 3600."""
    from dart_ev.traffic.costs import _parse_edgedata_sparse

    if not stage1_edgedata.is_file() or not stage4_edgedata.is_file():
        return {"status": "skipped", "reason": "missing_file"}
    b1 = _parse_edgedata_sparse(stage1_edgedata, bin_seconds)
    b4 = _parse_edgedata_sparse(stage4_edgedata, bin_seconds)
    first1 = {b: v for b, v in b1.items() if b < 3600}
    first4 = {b: v for b, v in b4.items() if b < 3600}
    n1 = sum(len(v) for v in first1.values())
    n4 = sum(len(v) for v in first4.values())
    # Sample overlap of travel times for common keys
    diffs = []
    for b in sorted(set(first1) & set(first4))[:20]:
        common = set(first1[b]) & set(first4[b])
        for eid in list(common)[:50]:
            t1 = first1[b][eid].get("traveltime")
            t4 = first4[b][eid].get("traveltime")
            if t1 is not None and t4 is not None and t1 == t1 and t4 == t4:
                diffs.append(abs(float(t1) - float(t4)))
    return {
        "status": "ok",
        "n_edge_records_first_hour_stage1": n1,
        "n_edge_records_first_hour_stage4": n4,
        "n_bins_first_hour_stage1": len(first1),
        "n_bins_first_hour_stage4": len(first4),
        "max_abs_tt_diff_sample": max(diffs) if diffs else None,
        "mean_abs_tt_diff_sample": (sum(diffs) / len(diffs)) if diffs else None,
        "n_diff_samples": len(diffs),
        "stage1_sha256": sha256_file(stage1_edgedata) if stage1_edgedata.is_file() else None,
        "stage4_sha256": sha256_file(stage4_edgedata) if stage4_edgedata.is_file() else None,
    }


def run_drainage_scenario(name: str, *, force: bool = False) -> dict[str, Any]:
    cfg4 = _stage4_cfg()
    end_s = int(cfg4["simulation"]["total_horizon_s"])
    period = int(cfg4["simulation"]["bin_seconds"])
    out_base = sim_out_dir(name)
    done = out_base / "run_summary.json"
    if done.is_file() and not force:
        return json.loads(done.read_text(encoding="utf-8"))

    sumo = sumo_binary("sumo")
    if sumo is None:
        return {"status": "blocked", "reason": "SUMO not available", "scenario": name}

    scen_dir = _scenario_dir()
    derived = _build_drainage_sumocfg(scen_dir, name, out_base, end_s=end_s, edgedata_period=period)
    tripinfo = out_base / f"{name}_tripinfo.xml"
    summary = out_base / f"{name}_summary.xml"
    edgedata = out_base / f"{name}_edgedata.xml"

    logger.info("Stage4 drainage SUMO %s end=%s", name, end_s)
    proc = subprocess.run(
        [str(sumo), "-c", str(derived)],
        cwd=str(out_base),
        capture_output=True,
        text=True,
        timeout=10800,
        check=False,
    )
    edgedata_ok = edgedata.is_file() and edgedata.stat().st_size > 0
    if proc.returncode == 0 and not edgedata_ok:
        proc = subprocess.run(
            [str(sumo), "-c", str(derived), "--edgedata-output", str(edgedata)],
            cwd=str(out_base),
            capture_output=True,
            text=True,
            timeout=10800,
            check=False,
        )
        edgedata_ok = edgedata.is_file() and edgedata.stat().st_size > 0

    stage1_ed = project_root() / "results" / "stage1" / "simulations" / name / f"{name}_edgedata.xml"
    first_hour = _compare_first_hour(stage1_ed, edgedata, period) if edgedata_ok else {"status": "no_edgedata"}

    result: dict[str, Any] = {
        "scenario": name,
        "status": "ok" if proc.returncode == 0 and edgedata_ok else "failed",
        "returncode": proc.returncode,
        "end_s": end_s,
        "drainage_extra_s": int(cfg4["simulation"]["drainage_extra_s"]),
        "derived_config": str(derived),
        "edgedata": str(edgedata) if edgedata_ok else None,
        "edgedata_ok": edgedata_ok,
        "edgedata_sha256": sha256_file(edgedata) if edgedata_ok else None,
        "summary_stats": _parse_summary_steps(summary),
        "tripinfo_stats": _parse_tripinfo_stats(tripinfo),
        "first_hour_compare": first_hour,
        "stdout_tail": (proc.stdout or "")[-2000:],
        "stderr_tail": (proc.stderr or "")[-2000:],
        "note": "No new demand inserted after official hour; routes unchanged; horizon extended for drainage edgeData.",
    }
    atomic_write_json(done, result)
    return result


def run_all_drainage(*, force: bool = False, scenarios: list[str] | None = None) -> dict[str, Any]:
    names = scenarios or list(SCENARIOS)
    results = {n: run_drainage_scenario(n, force=force) for n in names}
    out = project_root() / "results" / "stage4" / "simulations" / "all_drainage.json"
    atomic_write_json(out, {k: {kk: vv for kk, vv in v.items() if kk not in ("stdout_tail", "stderr_tail")} for k, v in results.items()})
    return results


def load_stage4_cost_bins(scenario: str, bin_seconds: int = 60):
    """Prefer Stage 4 drainage edgeData; fall back to Stage 1."""
    from dart_ev.traffic.costs import _parse_edgedata_sparse
    import pickle

    base4 = project_root() / "results" / "stage4" / "simulations" / scenario
    edgedata = base4 / f"{scenario}_edgedata.xml"
    cache = base4 / f"edgedata_bins_{bin_seconds}.sparse.pkl"
    meta_path = base4 / f"edgedata_bins_{bin_seconds}.meta.json"
    if edgedata.is_file():
        if cache.is_file() and meta_path.is_file():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("source_sha256") == sha256_file(edgedata):
                with cache.open("rb") as f:
                    return pickle.load(f)
        bins = _parse_edgedata_sparse(edgedata, bin_seconds=bin_seconds)
        with cache.open("wb") as f:
            pickle.dump(bins, f, protocol=pickle.HIGHEST_PROTOCOL)
        meta_path.write_text(
            json.dumps(
                {
                    "source_sha256": sha256_file(edgedata),
                    "bin_seconds": bin_seconds,
                    "n_bins": len(bins),
                    "n_edge_records": sum(len(v) for v in bins.values()),
                    "sparse": True,
                    "horizon": "stage4_drainage",
                    "interval_semantics": "end_leq_as_of_for_causal",
                }
            ),
            encoding="utf-8",
        )
        return bins
    from dart_ev.traffic.costs import load_scenario_cost_bins

    return load_scenario_cost_bins(scenario, bin_seconds=bin_seconds)
