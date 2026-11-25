"""Generate Markdown reports from computed artifacts (no fabricated numbers)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from dart_ev.data.manifest import load_manifest
from dart_ev.paths import config_path, project_root, reports_dir, results_dir
from dart_ev.pilot.gates import compute_gates
from dart_ev.util.env_info import collect_env_info


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def generate_reports(force: bool = False) -> dict[str, str]:
    reports_dir().mkdir(parents=True, exist_ok=True)
    gates = compute_gates(force=force)
    env = collect_env_info()
    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))

    # DATA_PROVENANCE
    prov_lines = ["# DATA_PROVENANCE", "", f"Generated UTC: {datetime.now(timezone.utc).isoformat()}", ""]
    for name in ("casablanca_sumo_v2_2", "casablanca_traffic_workbook", "charging_inventory", "vehicle_profiles"):
        m = load_manifest(name)
        if m:
            prov_lines.append(f"## {name}")
            prov_lines.append(f"- URL: {m.get('url')}")
            prov_lines.append(f"- License: {m.get('license')}")
            prov_lines.append(f"- Files: {len(m.get('files', []))}")
            prov_lines.append("")
    (reports_dir() / "DATA_PROVENANCE.md").write_text("\n".join(prov_lines), encoding="utf-8")

    audit_path = project_root() / "reports" / "DATA_AUDIT.json"
    if audit_path.is_file():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        ad = ["# DATA_AUDIT", "", "```json", json.dumps(audit, indent=2)[:120000], "```"]
        (reports_dir() / "DATA_AUDIT.md").write_text("\n".join(ad), encoding="utf-8")

    # SUMO_REPRODUCTION
    sim_rows = []
    sim_root = results_dir() / "simulations"
    for scenario in cfg.get("scenarios", {}).get("all", []):
        summary = sim_root / scenario / "run_summary.json"
        if not summary.is_file():
            sim_rows.append([scenario, "missing", "-", "-", "-", "-"])
            continue
        s = json.loads(summary.read_text(encoding="utf-8"))
        ts = s.get("summary_stats", {})
        tts = s.get("tripinfo_stats", {})
        sim_rows.append(
            [
                scenario,
                s.get("status", "?"),
                str(ts.get("inserted_final", "-")),
                str(ts.get("arrived_final", "-")),
                str(ts.get("teleports_max", "-")),
                str(tts.get("n_teleported_trips", "-")),
            ]
        )
    sumo_md = [
        "# SUMO_REPRODUCTION",
        "",
        _md_table(
            ["Scenario", "Status", "Inserted", "Arrived", "Teleports(max)", "Teleported trips"],
            sim_rows,
        ),
        "",
        "Outputs under `results/stage1/simulations/<scenario>/` (source `output/` untouched).",
    ]
    (reports_dir() / "SUMO_REPRODUCTION.md").write_text("\n".join(sumo_md), encoding="utf-8")

    # ENERGY_VALIDATION
    eval_path = results_dir() / "energy" / "validation.json"
    if eval_path.is_file():
        ev = json.loads(eval_path.read_text(encoding="utf-8"))
        ev_md = [
            "# ENERGY_VALIDATION",
            "",
            "## Fitted parameters",
            f"- alpha (kWh/km): {ev.get('params', {}).get('alpha_kwh_per_km')}",
            f"- P_aux (kW): {ev.get('params', {}).get('p_aux_kw')}",
            "",
            "## Holdout metrics",
            "```json",
            json.dumps(ev.get("holdout_metrics", {}), indent=2),
            "```",
        ]
        (reports_dir() / "ENERGY_VALIDATION.md").write_text("\n".join(ev_md), encoding="utf-8")

    outcomes = results_dir() / "pilot_outcomes.csv"
    outcome_note = "pilot_outcomes.csv not found"
    if outcomes.is_file():
        df = pd.read_csv(outcomes)
        outcome_note = f"{len(df)} rows; policies={df['policy'].dropna().unique().tolist() if 'policy' in df else []}"

    opp_lines = [
        "# OPPORTUNITY_AUDIT",
        "",
        f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
        "",
        f"**Verdict:** {gates.get('verdict')}",
        "",
        f"Pilot outcomes: {outcome_note}",
        "",
        "## Gates",
        "",
    ]
    for g in gates.get("gates", []):
        opp_lines.append(
            f"- **{g.get('gate')}**: {'PASS' if g.get('passed') else 'FAIL'} — evidence {g.get('evidence')}"
        )
        for key in sorted(g):
            if key.endswith("numerator") or key.endswith("denominator") or key.endswith("fraction"):
                opp_lines.append(f"  - {key}: {g[key]}")
    opp_lines.extend(["", "## Full gate JSON", "```json", json.dumps(gates, indent=2), "```"])
    opp_md = reports_dir() / "OPPORTUNITY_AUDIT.md"
    opp_md.write_text("\n".join(opp_lines), encoding="utf-8")

    (reports_dir() / "ENVIRONMENT.txt").write_text(json.dumps(env, indent=2), encoding="utf-8")

    model = [
        "# MODEL_CONTRACT",
        "",
        "- Causal costs use only bins with `begin <= depart_time` (see `traffic/costs.py`).",
        "- Hindsight/retrospective costs used only for policy H evaluation.",
        "- Energy surrogate: `E = alpha*km + P_aux*hours` (nonnegative pilot).",
        "- FIFO: not guaranteed for edge-bin travel times; sequential replay documents limitation.",
        "- A_k: k-th smallest continuation energy over distinct snapped sites.",
    ]
    (reports_dir() / "MODEL_CONTRACT.md").write_text("\n".join(model), encoding="utf-8")

    return {
        "opportunity_audit_md": str(opp_md),
        "opportunity_audit_json": str(reports_dir() / "OPPORTUNITY_AUDIT.json"),
        "environment": str(reports_dir() / "ENVIRONMENT.txt"),
        "verdict": gates.get("verdict", "UNKNOWN"),
    }