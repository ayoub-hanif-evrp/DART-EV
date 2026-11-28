#!/usr/bin/env python3
"""Isolated worktree reproducibility check for Stage 05 closeout.

Uses only committed files at HEAD (plus a datasets junction for network access).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


def _run(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> dict:
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True)
    return {
        "cmd": " ".join(cmd),
        "returncode": proc.returncode,
        "runtime_s": round(time.time() - t0, 2),
        "stdout_tail": (proc.stdout or "")[-2500:],
        "stderr_tail": (proc.stderr or "")[-2500:],
    }


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    sumo_home = os.environ.get("SUMO_HOME", r"C:\Program Files (x86)\SUMO")
    work = Path(tempfile.mkdtemp(prefix="dart_ev_stage5_repro_"))
    report: dict = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_repo": str(root),
        "worktree": str(work),
        "steps": [],
    }
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        report["source_head"] = head
        r = _run(["git", "worktree", "add", "--detach", str(work), head], cwd=root, env=os.environ.copy())
        report["steps"].append({"name": "worktree_add", **r})
        if r["returncode"] != 0:
            raise RuntimeError(f"worktree add failed: {r['stderr_tail']}")

        # Datasets are large/licensed; junction to verified local cache when present.
        src_ds = root / "datasets"
        dst_ds = work / "datasets"
        if src_ds.is_dir() and not dst_ds.exists():
            jr = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(dst_ds), str(src_ds)],
                capture_output=True,
                text=True,
            )
            report["datasets_link"] = {
                "returncode": jr.returncode,
                "stdout": (jr.stdout or "")[:200],
                "stderr": (jr.stderr or "")[:200],
            }

        env = os.environ.copy()
        env["SUMO_HOME"] = sumo_home
        env["PYTHONPATH"] = f"{work / 'src'};{Path(sumo_home) / 'tools'}"

        report["steps"].append(
            {
                "name": "pytest_stage5",
                **_run(
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        "tests/test_stage5_corrections.py",
                        "tests/test_stage5_estimators.py",
                        "-q",
                    ],
                    cwd=work,
                    env=env,
                ),
            }
        )
        report["steps"].append(
            {
                "name": "regenerate_figures",
                **_run(
                    [sys.executable, "scripts/stage5_make_figures.py", "--force"],
                    cwd=work,
                    env=env,
                ),
            }
        )
        report["steps"].append(
            {
                "name": "recompute_gates",
                **_run(
                    [
                        sys.executable,
                        "-c",
                        (
                            "from dart_ev.stage5.gates_v5 import compute_gates_v5; "
                            "g=compute_gates_v5(force=True); "
                            "import json; "
                            "print(json.dumps({"
                            "'verdict': g.get('measurement_verdict'), "
                            "'accounting_complete': g['integrity_gate']['cardinality'].get('accounting_complete'), "
                            "'outcome_rows_joined': g['integrity_gate']['cardinality'].get('outcome_rows_joined')"
                            "}))"
                        ),
                    ],
                    cwd=work,
                    env=env,
                ),
            }
        )

        # Optional: regenerate one primary isolated probe if SUMO + background routes exist.
        smoke_cmd = (
            "from pathlib import Path; import json, os; "
            "from dart_ev.paths import sumo_binary, project_root; "
            "from dart_ev.stage5.parallel_probes import _one_probe; "
            "from dart_ev.stage5.endpoints import sumo_route_edges; "
            "from dart_ev.network.graph import load_net_path; "
            "from dart_ev.traffic.simulate import _scenario_dir; "
            "import pandas as pd; "
            "root=project_root(); "
            "ok_sumo=sumo_binary('sumo') is not None; "
            "paths=root/'results'/'stage5'/'primary_test'/'paths.csv'; "
            "bg=root/'datasets'; "
            "out={'sumo': ok_sumo, 'paths': paths.is_file()}; "
            "print(json.dumps(out))"
        )
        report["steps"].append(
            {
                "name": "smoke_precheck",
                **_run([sys.executable, "-c", smoke_cmd], cwd=work, env=env),
            }
        )

        fig_manifest = work / "results" / "stage5" / "figures" / "figure_manifest.json"
        report["figure_manifest_present"] = fig_manifest.is_file()
        if fig_manifest.is_file():
            man = json.loads(fig_manifest.read_text(encoding="utf-8"))
            report["figure_n_files"] = len(man.get("files", []))
            report["main_figures"] = man.get("main_figures")

        ok = True
        for s in report["steps"]:
            if s["name"] in {"worktree_add", "pytest_stage5", "regenerate_figures", "recompute_gates"}:
                if s.get("returncode", 1) != 0:
                    ok = False
        report["status"] = "pass" if ok else "fail"
    except Exception as e:  # noqa: BLE001
        report["status"] = "error"
        report["error"] = str(e)
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(work)], cwd=root, capture_output=True)
        report["worktree_removed"] = True

    out = root / "reports" / "stage5" / "CLEAN_CLONE_REPRO.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md = root / "reports" / "stage5" / "CLEAN_CLONE_REPRO.md"
    md.write_text(
        "\n".join(
            [
                "# Clean-clone reproducibility (Stage 05)",
                "",
                f"- Status: **{report.get('status')}**",
                f"- Source HEAD: `{report.get('source_head')}`",
                f"- Generated: {report.get('generated_utc')}",
                f"- Machine-readable: `reports/stage5/CLEAN_CLONE_REPRO.json`",
                "",
                "## Steps",
                "",
                *[
                    f"- `{s['name']}`: exit {s.get('returncode')} ({s.get('runtime_s')} s)"
                    for s in report.get("steps", [])
                ],
                "",
                "## Notes",
                "",
                "- Worktree uses committed files only (no local `probes_isolated` trees).",
                "- Figures and gates regenerated from compact committed CSVs.",
                "- Full multi-hour SUMO campaign replay is documented in `REPRODUCIBILITY.md`, not re-executed here.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": report.get("status"), "report_json": str(out), "report_md": str(md)}, indent=2))
    return 0 if report.get("status") == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
