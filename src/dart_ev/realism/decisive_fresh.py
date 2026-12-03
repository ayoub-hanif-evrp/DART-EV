"""Fresh-process replication of decisive part 1 (amendment 01).

One fresh Python process per (sequence, repeat, method): 8 x 5 x 3 = 120
serial workers.  Each worker executes exactly the part-1 logic of
dart_ev.realism.decisive._run_part1_method and records per-phase solver
service, pipeline time, peak working set and correctness checks.
Checkpoint files live in tmp/decisive_fresh (ignored); the assembled rows
are deposited as results/source/decisive_fresh_rows.json and summarized
into the part1_fresh_process key of decisive_summary.json (the frozen
in-process keys are never modified).
"""

import argparse
from collections import defaultdict
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "results/source"
SCRATCH = ROOT / "tmp/decisive_fresh"
REPEATS = 5


def _peak_rss_mib():
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("page_faults", ctypes.c_uint32),
                    ("peak_ws", ctypes.c_size_t), ("ws", ctypes.c_size_t),
                    ("q1", ctypes.c_size_t), ("q2", ctypes.c_size_t),
                    ("q3", ctypes.c_size_t), ("q4", ctypes.c_size_t),
                    ("q5", ctypes.c_size_t), ("q6", ctypes.c_size_t)]

    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi = ctypes.windll.psapi
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    psapi.GetProcessMemoryInfo.restype = ctypes.c_bool
    ok = psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    return round(counters.peak_ws / 2**20, 1) if ok else None


def _worker(sequence, repeat, method, out_path):
    from dart_ev.realism.decisive import _make_factory, _phases, _run_part1_method, PAIRS
    from dart_ev.realism.online import OnlineFootprint
    from dart_ev.realism.release_study import inputs

    started = perf_counter_ns()
    inp = inputs()
    release, _, _, topology, _, _ = inp
    footprint = OnlineFootprint(topology)
    origins = [topology["origins"][i] for i in PAIRS[sequence]]
    phases, base = _phases(inp, sequence, _make_factory(inp))
    rows = _run_part1_method(inp, release, sequence, repeat, method,
                             footprint, origins, phases, base)
    payload = {"sequence": sequence, "repeat": repeat, "method": method,
               "rows": rows, "peak_rss_mib": _peak_rss_mib(),
               "worker_wall_ms": round((perf_counter_ns() - started) / 1e6, 1),
               "python": sys.version.split()[0]}
    Path(out_path).write_text(json.dumps(payload), encoding="utf-8")


def _run():
    from dart_ev.realism.decisive import METHODS

    SCRATCH.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    jobs = [(seq, rep, METHODS[(rep + seq + j) % len(METHODS)])
            for seq in range(8) for rep in range(REPEATS) for j in range(len(METHODS))]
    for n, (seq, rep, method) in enumerate(jobs, 1):
        out = SCRATCH / f"s{seq}_r{rep}_{method}.json"
        if out.exists():
            continue
        subprocess.run([sys.executable, "-m", "dart_ev.realism.decisive_fresh",
                        "worker", str(seq), str(rep), method, str(out)],
                       check=True, env=env, cwd=ROOT)
        print(f"worker {n}/{len(jobs)} seq={seq} rep={rep} {method}", flush=True)
    workers, rows = [], []
    for path in sorted(SCRATCH.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        workers.append({k: payload[k] for k in
                        ("sequence", "repeat", "method", "peak_rss_mib", "worker_wall_ms", "python")})
        rows += payload["rows"]
    (SOURCE / "decisive_fresh_rows.json").write_text(
        json.dumps({"protocol": "fresh process per (sequence, repeat, method); 5 repeats; serial",
                    "workers": workers, "rows": rows}), encoding="utf-8")
    print(f"assembled {len(rows)} rows from {len(workers)} workers")


def _analyze():
    from dart_ev.realism.decisive import METHODS, _bootstrap_median

    data = json.loads((SOURCE / "decisive_fresh_rows.json").read_text(encoding="utf-8"))
    part1 = data["rows"]
    by_cell = defaultdict(set)
    for row in part1:
        by_cell[(row["sequence"], row["repeat"], row["phase"])].add(
            (row["rows_signature"]["thresholds"], row["rows_signature"]["witnesses"]))
    mismatches = {str(k): len(v) for k, v in by_cell.items() if len(v) != 1}
    replays_ok = all(row["witness_replay_ok"] in (True, None) for row in part1)
    sequences = {}
    for draw in range(8):
        per_method = {}
        for method in METHODS:
            by_repeat = defaultdict(list)
            for row in part1:
                if row["sequence"] == draw and row["method"] == method:
                    by_repeat[row["repeat"]].append(row)
            totals = [sum(r["solver_service_ms"] for r in by_repeat[rep]) for rep in sorted(by_repeat)]
            nonempty = [sum(r["solver_service_ms"] for r in by_repeat[rep]
                            if r["phase"] != "empty control") for rep in sorted(by_repeat)]
            from statistics import median
            per_method[method] = {"total_ms_median": median(totals),
                                  "nonempty_ms_median": median(nonempty)}
        sequences[str(draw)] = {
            "per_method": per_method,
            "fastest": min(per_method, key=lambda m: per_method[m]["total_ms_median"]),
        }

    def ratios(name):
        values = []
        for draw in range(8):
            entry = sequences[str(draw)]["per_method"]
            best = min(v["total_ms_median"] for m, v in entry.items() if m != name)
            values.append(entry[name]["total_ms_median"] / best if best else float("inf"))
        return _bootstrap_median(values)

    summary = json.loads((SOURCE / "decisive_summary.json").read_text(encoding="utf-8"))
    summary["part1_fresh_process"] = {
        "sequences": sequences,
        "repair_ratio_vs_fastest_other": ratios("index-repair"),
        "adaptive_ratio_vs_fastest_other": ratios("index-adaptive"),
        "signature_mismatch_cells": mismatches,
        "witness_replays_ok": replays_ok,
        "peak_rss_mib_max": max(w["peak_rss_mib"] for w in data["workers"]
                                if w["peak_rss_mib"] is not None),
    }
    (SOURCE / "decisive_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary["part1_fresh_process"], indent=1)[:1200])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    worker = sub.add_parser("worker")
    worker.add_argument("sequence", type=int)
    worker.add_argument("repeat", type=int)
    worker.add_argument("method")
    worker.add_argument("out")
    sub.add_parser("run")
    sub.add_parser("analyze")
    args = parser.parse_args()
    if args.mode == "worker":
        _worker(args.sequence, args.repeat, args.method, args.out)
    elif args.mode == "run":
        _run()
    else:
        _analyze()


if __name__ == "__main__":
    main()
