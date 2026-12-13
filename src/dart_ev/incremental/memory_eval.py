"""Isolated memory / representation evaluation (STEP 12).

Each method runs in a **fresh subprocess** so peak RSS is not attributed across
methods. Windows peak working-set via ``GetProcessMemoryInfo``; tracemalloc as
a portable secondary. No mixed-method process high-water marks.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tracemalloc
from pathlib import Path
from time import perf_counter_ns

from dart_ev.incremental.energy import clear_inverse_cache, inverse_cache_info
from dart_ev.incremental.fixtures import tiny
from dart_ev.incremental.graph import Arc, Batch, Graph


ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "results" / "v2" / "memory_eval"
METHODS = (
    "graph-only",
    "index-topk",
    "index-allsite",
    "demand-driven",
    "forward",
    "cert-baseline",
    "selective-demand",
)


def peak_rss_bytes():
    """Peak working set (Windows) or None if unavailable."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t),
            ]

        psapi = ctypes.WinDLL("psapi")
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        GetProcessMemoryInfo = psapi.GetProcessMemoryInfo
        GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX),
            wintypes.DWORD,
        ]
        GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = PROCESS_MEMORY_COUNTERS_EX()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
        handle = kernel32.GetCurrentProcess()
        if not GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return int(counters.PeakWorkingSetSize)
    except Exception:  # noqa: BLE001
        return None


def _estimate_label_bytes(rows):
    # Rough: each Label ~ 3 ints + dict entry overhead (order-of-magnitude).
    n = 0
    if isinstance(rows, list):
        for bucket in rows:
            n += len(bucket) if isinstance(bucket, dict) else 0
    elif isinstance(rows, dict):
        n = sum(len(v) if isinstance(v, dict) else 1 for v in rows.values())
    return n, n * 64


def build_fixture(seed=12001):
    rng, grid, states, arcs, terminals, _ = tiny(seed)
    # Enlarge slightly for measurable structure without a campaign.
    return Graph(grid, states, arcs, terminals), rng


def run_method(method: str, seed: int = 12001, revisions: int = 3) -> dict:
    clear_inverse_cache()
    tracemalloc.start()
    t0 = perf_counter_ns()
    graph, rng = build_fixture(seed)
    n_states = len(graph.states)
    n_arcs = len(graph.arcs)
    label_count = 0
    label_bytes = 0
    cert_bytes = 0

    if method == "graph-only":
        pass
    elif method == "index-topk":
        from dart_ev.incremental import Index
        idx = Index(graph, 2, all_sites=False)
        idx.labels(0)
        label_count, label_bytes = _estimate_label_bytes(idx.rows)
    elif method == "index-allsite":
        from dart_ev.incremental import Index
        idx = Index(graph, 2, all_sites=True)
        idx.labels(0)
        label_count, label_bytes = _estimate_label_bytes(idx.rows)
    elif method == "demand-driven":
        from dart_ev.incremental.forward_search import DemandDrivenBackward
        dem = DemandDrivenBackward(graph, 2)
        dem.labels(0)
        label_count, label_bytes = _estimate_label_bytes(dem.rows)
    elif method == "forward":
        from dart_ev.incremental.forward_search import ForwardModel
        fwd = ForwardModel(graph)
        fwd.rank_thresholds(0, 2, witnesses=False)
        label_count, label_bytes = 0, 0
    elif method == "cert-baseline":
        from dart_ev.certified import CertifiedRequest, SolveMode, solve
        result = solve(graph, CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT))
        cert_bytes = len(json.dumps(result.to_dict()).encode())
        label_count = result.expanded_states
    elif method == "selective-demand":
        from dart_ev.comparators.selective_demand import SelectiveDemandCache
        sel = SelectiveDemandCache(graph, 2)
        sel.labels(0)
        label_count = sel.memory_rows()
        label_bytes = label_count * 64
    else:
        raise ValueError(method)

    # A few revisions to observe accumulation (no inactive GC — correctness first).
    for i in range(revisions):
        existing = list(graph.arcs)
        if not existing:
            break
        if i % 2 == 0 and existing:
            aid = existing[i % len(existing)]
            old = graph.arcs[aid].arc
            graph.apply(Batch(upsert=(Arc(old.id, old.source, old.target, (i + 1, -(i % 3))),)))
        else:
            state = i % len(graph.states)
            site = 100 + i
            enabled = site not in graph.terminals[state]
            graph.apply(Batch(terminals=((state, site, enabled),)))
        if method == "index-topk":
            from dart_ev.incremental import Index
            idx = Index(graph, 2, all_sites=False)
            idx.labels(0)
            label_count, label_bytes = _estimate_label_bytes(idx.rows)
        elif method == "index-allsite":
            from dart_ev.incremental import Index
            idx = Index(graph, 2, all_sites=True)
            idx.labels(0)
            label_count, label_bytes = _estimate_label_bytes(idx.rows)
        elif method == "demand-driven":
            dem.labels(0)
            label_count, label_bytes = _estimate_label_bytes(dem.rows)
        elif method == "forward":
            from dart_ev.incremental.forward_search import ForwardModel
            ForwardModel(graph).rank_thresholds(0, 2, witnesses=False)
        elif method == "cert-baseline":
            from dart_ev.certified import CertifiedRequest, SolveMode, solve
            result = solve(graph, CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT))
            cert_bytes = len(json.dumps(result.to_dict()).encode())
            label_count = result.expanded_states
        elif method == "selective-demand":
            dirty = set(range(min(3, len(graph.states))))
            sel.observe_apply(dirty, Batch())
            sel.labels(0)
            label_count = sel.memory_rows()
            label_bytes = label_count * 64

    elapsed_ms = (perf_counter_ns() - t0) / 1e6
    current, peak_trace = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    info = inverse_cache_info()
    return {
        "method": method,
        "seed": seed,
        "n_states": n_states,
        "n_arcs": n_arcs,
        "revisions": revisions,
        "elapsed_ms": round(elapsed_ms, 6),
        "peak_rss_bytes": peak_rss_bytes(),
        "tracemalloc_current_bytes": current,
        "tracemalloc_peak_bytes": peak_trace,
        "label_count": label_count,
        "label_bytes_estimate": label_bytes,
        "certificate_json_bytes": cert_bytes,
        "inverse_cache_hits": info.hits,
        "inverse_cache_misses": info.misses,
        "inverse_cache_size": info.currsize,
        "pid": os.getpid(),
        "platform": sys.platform,
    }


def _worker_main():
    method = sys.argv[1]
    seed = int(sys.argv[2])
    revisions = int(sys.argv[3])
    print(json.dumps(run_method(method, seed, revisions)))


def run_isolated(methods=None, seed=12001, revisions=3):
    """Spawn one fresh interpreter per method; return rows."""
    methods = list(methods or METHODS)
    rows = []
    module = "dart_ev.incremental.memory_eval"
    for method in methods:
        cmd = [sys.executable, "-c",
               f"from {module} import run_method; import json; print(json.dumps(run_method({method!r}, {seed}, {revisions})))"]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            rows.append({
                "method": method,
                "error": proc.stderr[-2000:],
                "returncode": proc.returncode,
            })
            continue
        line = proc.stdout.strip().splitlines()[-1]
        rows.append(json.loads(line))
    return rows


def profile_components(seed=12001):
    """Lightweight in-process component timing (not for RSS attribution)."""
    from time import perf_counter_ns
    from dart_ev.incremental import Index
    from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
    from dart_ev.incremental.energy import Inverse

    clear_inverse_cache()
    parts = {}
    t0 = perf_counter_ns()
    graph, _ = build_fixture(seed)
    parts["graph_build_ms"] = (perf_counter_ns() - t0) / 1e6

    t0 = perf_counter_ns()
    for m in graph.arcs.values():
        Inverse.compile(m.arc.samples, graph.grid.capacity_wh, graph.grid.reserve_wh)
    parts["inverse_recompile_all_ms"] = (perf_counter_ns() - t0) / 1e6
    parts["inverse_cache_after_recompile"] = inverse_cache_info()._asdict()

    t0 = perf_counter_ns()
    Index(graph, 2)
    parts["index_topk_build_ms"] = (perf_counter_ns() - t0) / 1e6

    t0 = perf_counter_ns()
    DemandDrivenBackward(graph, 2).labels(0)
    parts["demand_query_ms"] = (perf_counter_ns() - t0) / 1e6

    t0 = perf_counter_ns()
    ForwardModel(graph).rank_thresholds(0, 2, witnesses=False)
    parts["forward_query_ms"] = (perf_counter_ns() - t0) / 1e6

    return parts


def summarize(rows, profile):
    graph_only = next((r for r in rows if r.get("method") == "graph-only" and "error" not in r), None)
    baseline_rss = graph_only.get("peak_rss_bytes") if graph_only else None
    findings = []
    # Intern effect: cache hits should be >0 when rebuilds share samples
    hits = sum(r.get("inverse_cache_hits", 0) for r in rows if "error" not in r)
    if hits == 0:
        findings.append(
            "Inverse interning registered misses only on tiny distinct-sample fixtures; "
            "no measurable RSS win claimed."
        )
    else:
        findings.append(
            f"Inverse intern cache recorded {hits} hits across isolated runs "
            "(representation sharing; not an algorithmic complexity change)."
        )
    findings.append(
        "Inactive-state GC not implemented: requires a live-reference proof "
        "(prefer correctness over aggressive collection)."
    )
    # Compare RSS deltas vs graph-only when available; else tracemalloc peaks.
    deltas = {}
    trace_deltas = {}
    baseline_trace = graph_only.get("tracemalloc_peak_bytes") if graph_only else None
    for r in rows:
        if "error" in r:
            continue
        if baseline_rss is not None and r.get("peak_rss_bytes") is not None:
            deltas[r["method"]] = r["peak_rss_bytes"] - baseline_rss
        if baseline_trace is not None and r.get("tracemalloc_peak_bytes") is not None:
            trace_deltas[r["method"]] = r["tracemalloc_peak_bytes"] - baseline_trace
    if not deltas:
        findings.append(
            "Peak RSS unavailable or null in this environment; reporting tracemalloc "
            "peak deltas vs graph-only as portable secondary (not OS RSS)."
        )
    return {
        "n_methods": len(rows),
        "graph_only_peak_rss_bytes": baseline_rss,
        "rss_delta_vs_graph_only": deltas,
        "tracemalloc_peak_delta_vs_graph_only": trace_deltas,
        "profile_components": profile,
        "findings": findings,
        "representation_change": "Inverse.compile lru_cache interning (maxsize=65536)",
        "language_ablation": "None — pure Python; no Rust/C++/Numba in this step",
        "methodology": (
            "One fresh Python process per method; peak RSS via GetProcessMemoryInfo on "
            "Windows when available; tracemalloc peak secondary; label_count distinct from RAM"
        ),
    }


def run_eval():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    profile = profile_components()
    rows = run_isolated()
    summary = summarize(rows, profile)
    (OUT_DIR / "rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    report = [
        "# Isolated memory evaluation (STEP 12)",
        "",
        f"**Representation change:** {summary['representation_change']}",
        f"**Language ablation:** {summary['language_ablation']}",
        "",
        "## Methodology",
        "",
        summary["methodology"],
        "",
        "## Findings",
        "",
    ]
    for f in summary["findings"]:
        report.append(f"- {f}")
    report += [
        "",
        "## Peak RSS delta vs graph-only (bytes)",
        "",
        "```json",
        json.dumps(summary["rss_delta_vs_graph_only"], indent=2),
        "```",
        "",
        "## Tracemalloc peak delta vs graph-only (bytes)",
        "",
        "```json",
        json.dumps(summary["tracemalloc_peak_delta_vs_graph_only"], indent=2),
        "```",
        "",
        "## Component profile (in-process, not RSS)",
        "",
        "```json",
        json.dumps(profile, indent=2),
        "```",
        "",
    ]
    (OUT_DIR / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    return {"rows": rows, "summary": summary, "out_dir": str(OUT_DIR)}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in METHODS:
        _worker_main()
    else:
        print(json.dumps(run_eval()["summary"], indent=2))
