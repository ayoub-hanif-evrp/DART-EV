"""Check inherited evidence, existing tests, and pinned experiment inputs."""

from __future__ import annotations

import csv
import ctypes
import os
import platform
import re
import shutil
import subprocess
import sys
from importlib import metadata
from statistics import mean, stdev
from uuid import uuid4

from scipy.stats import t

from dart_ev.stage7.common import (
    OUTPUT,
    RAW,
    ROOT,
    configuration,
    load_sumo,
    read,
    require,
    save,
    sha,
)
from dart_ev.stage7.design import source_paths


def run(*args, check=True):
    outcome = subprocess.run(args, cwd=ROOT, check=check, capture_output=True, text=True)
    return outcome.stdout.rstrip()


def main():
    cfg = configuration()
    old = ROOT/"results/stage5_1"
    p5 = run(sys.executable,"scripts/stage5_1_p5_manifest.py","--verify")
    p6 = run(sys.executable,"paper/stage5_1/build_tables.py","--verify")
    prior, net, demands = source_paths()
    freeze = read(old/"p4/lock.json")["file_sha256"]
    for name, expected in freeze.items():
        data = (ROOT/name).read_text(encoding="utf-8").encode()
        require(__import__("hashlib").sha256(data).hexdigest()==expected, f"prior locked file changed: {name}")
    draft_diff = run("git","diff",cfg["base_commit"],"--name-only","--","paper","reports/stage5_1", "results/stage5_1")
    require(not draft_diff, "older paper or evidence changed")
    with (old/"p5/draw_effects.csv").open(encoding="utf-8",newline="") as f:
        points = [float(row["freshness_U_s"])-float(row["freshness_R_s"]) for row in csv.DictReader(f)]
    mu = mean(points)
    half = float(t.ppf(.975,len(points)-1))*stdev(points)/(len(points)**.5)
    require(len(points)==20 and round(mu,2)==11.15 and [round(mu-half,2),round(mu+half,2)]==[7.75,14.55],
            "prior draw headline differs")
    archives = []
    for phase, attempt, index in [("p4","p4-confirmatory-v1","full_archive_index.json"),
                                 ("p3_r1","p3-r1-v1","full_raw_evidence_index.json")]:
        evidence = read(old / phase / index)
        file = old/"raw"/attempt/evidence["archive_name"]
        observed = sha(file) if file.is_file() else None
        archives.append({"file":file.relative_to(ROOT).as_posix(),"available":file.is_file(),
                         "sha256":observed,"match":observed==evidence["archive_sha256"]})
    binary = load_sumo()
    version = run(str(binary),"--version").splitlines()[0]
    require(version.endswith(cfg["binary_version"]), "pinned SUMO required")
    disk = shutil.disk_usage(ROOT)
    memory = ctypes.c_ulonglong()
    if os.name=="nt":
        ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(memory))
    baseline_test = r"""
import sys
from pathlib import Path
import pytest
base = Path(sys.argv[1])
base.parent.mkdir(parents=True,exist_ok=True)
mkdir = Path.mkdir
if sys.platform == 'win32':
    def win_mkdir(path, mode=0o777, parents=False, exist_ok=False):
        return mkdir(path, 0o777 if mode == 0o700 else mode, parents, exist_ok)
    Path.mkdir = win_mkdir
raise SystemExit(pytest.main(['-p','no:cacheprovider','--basetemp',str(base),
                              '-k','not stage7']))
"""
    test_temp = RAW/f"preflight-tests-{uuid4().hex[:8]}"
    test_run = subprocess.run([sys.executable,"-c",baseline_test,str(test_temp)], cwd=ROOT,
                              capture_output=True,text=True,check=False)
    test_log = test_run.stdout + test_run.stderr
    require(test_run.returncode == 0, test_log)
    counts = {name:int(count) for count,name in re.findall(r"(\d+) (passed|skipped|deselected)", test_log)}
    result = {"starting_ref":cfg["base_commit"],"current_head":run("git","rev-parse","HEAD"),
              "branch":run("git","branch","--show-current"),"tracked_status":run("git","status","--short","--untracked-files=no"),
              "system":{"os":platform.platform(),"cpu":os.environ.get("PROCESSOR_IDENTIFIER",platform.processor()),
                        "logical_cpus":os.cpu_count(),"physical_memory_bytes":memory.value*1024,
                        "free_bytes":disk.free,"disk_total_bytes":disk.total},
              "python":sys.version,"packages":{key:metadata.version(key) for key in ("numpy","scipy","pandas","matplotlib","PyYAML","pytest")},
              "sumo":{"file":str(binary),"version":version,"sha256":sha(binary)},
              "dataset":{"network":net.relative_to(ROOT).as_posix(),"network_sha256":sha(net),"provenance":"Zenodo 10.5281/zenodo.21794792",
                         "demands":{k:{"file":p.relative_to(ROOT).as_posix(),"sha256":sha(p)} for k,p in demands.items()},
                         "prior_pinned_match":sha(net)==prior["network_sha256"]},
              "archived_prior_evidence":archives,"p5_check":p5,"p6_check":p6,"p4_frozen_paths":freeze,
              "previous_interaction":{"n":len(points),"mean_s":mu,"t95_s":[mu-half,mu+half]},
              "tests":counts,"test_output":test_log,
              "legacy_skip_reason":"Long SUMO smoke test is opt-in via RUN_SUMO_SIM."}
    save(OUTPUT/"preflight.json",result)
    print("Prior evidence, toolchain and existing tests verified",counts,flush=True)


if __name__ == "__main__":
    main()
