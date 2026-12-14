"""Deposit Phase 2 scientific analysis from confirmatory rows + side panels."""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "confirmatory"
METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "snapshot-cache",
]


def _median(xs):
    return statistics.median(xs) if xs else None


def load_rows():
    path = OUT / "rows.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def paired_strata(rows):
    ok = [r for r in rows if r.get("status") == "ok"]
    life = {}
    for r in ok:
        key = (r["stratum"], r["trace_id"], r["method"])
        life.setdefault(key, []).append(r["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}

    tables = []
    for stratum in sorted({k[0] for k in life_med}):
        traces = sorted({k[1] for k in life_med if k[0] == stratum})
        ratios = {m: [] for m in METHODS if m != "index-topk"}
        wins = {m: 0 for m in METHODS if m != "index-topk"}
        losses = {m: 0 for m in METHODS if m != "index-topk"}
        idx_times = []
        fastest_ratios = []
        for tid in traces:
            if (stratum, tid, "index-topk") not in life_med:
                continue
            t_idx = life_med[(stratum, tid, "index-topk")]
            idx_times.append(t_idx)
            others = {
                m: life_med[(stratum, tid, m)]
                for m in METHODS
                if m != "index-topk" and (stratum, tid, m) in life_med
            }
            if others:
                fastest = min(others.values())
                fastest_ratios.append(fastest / t_idx if t_idx > 0 else None)
            for m, t_m in others.items():
                ratio = t_m / t_idx if t_idx > 0 else None
                if ratio is None:
                    continue
                ratios[m].append(ratio)
                if ratio > 1:
                    wins[m] += 1
                elif ratio < 1:
                    losses[m] += 1
        tables.append({
            "stratum": stratum,
            "n_traces": len(idx_times),
            "median_index_ms": _median(idx_times),
            "median_ratio_baseline_over_index": {m: _median(v) for m, v in ratios.items()},
            "wins_baseline_slower": {m: {"wins": wins[m], "losses": losses[m], "n": len(ratios[m])}
                                    for m in ratios},
            "median_fastest_baseline_over_index": _median([x for x in fastest_ratios if x is not None]),
        })
    return tables, life_med


def break_even_curves(rows):
    """Empirical prefix lifecycle ratios vs rebuild and snapshot where present."""
    ok = [r for r in rows if r.get("status") == "ok" and r.get("prefixes")]
    by = defaultdict(list)
    for r in ok:
        by[(r["stratum"], r["trace_id"], r["timing_repeat"], r["method"])].append(r)
    out = []
    strata = sorted({r["stratum"] for r in ok})
    for stratum in strata:
        traces = sorted({r["trace_id"] for r in ok if r["stratum"] == stratum})
        prefix_ratios = defaultdict(lambda: defaultdict(list))
        for tid in traces:
            # median over timing reps per method
            method_pref = {}
            for m in METHODS:
                prefs = []
                for rep in (0, 1):
                    key = (stratum, tid, rep, m)
                    if key not in by:
                        continue
                    prefs.append({p["prefix"]: p["lifecycle_ms"] for p in by[key][0]["prefixes"]})
                if not prefs:
                    continue
                keys = sorted(prefs[0])
                method_pref[m] = {
                    pref: statistics.median([p[pref] for p in prefs if pref in p]) for pref in keys
                }
            if "index-topk" not in method_pref:
                continue
            for m in METHODS:
                if m == "index-topk" or m not in method_pref:
                    continue
                for pref, t_m in method_pref[m].items():
                    t_i = method_pref["index-topk"].get(pref)
                    if t_i and t_i > 0:
                        prefix_ratios[pref][m].append(t_m / t_i)
        out.append({
            "stratum": stratum,
            "prefix_median_ratio_baseline_over_index": {
                str(pref): {m: _median(vs) for m, vs in mmap.items()}
                for pref, mmap in sorted(prefix_ratios.items())
            },
        })
    return out


def memory_table(rows):
    mem = [r for r in rows if r.get("peak_rss_mib") is not None]
    return [{
        "trace_id": r["trace_id"],
        "method": r["method"],
        "peak_rss_mib": r["peak_rss_mib"],
        "stratum": r["stratum"],
    } for r in mem]


def correctness(rows, summary):
    return {
        "n_rows": len(rows),
        "n_ok": sum(1 for r in rows if r.get("status") == "ok"),
        "n_resource_limit": sum(1 for r in rows if r.get("status") == "resource_limit"),
        "n_failed": sum(1 for r in rows if r.get("status") not in {"ok", "resource_limit"}),
        "n_mismatch_trace_reps": summary.get("n_mismatch_trace_reps"),
        "cross_checks_failed": [
            c for c in summary.get("cross_checks", []) if not c.get("ok")
        ],
        "completion_rate": (
            sum(1 for r in rows if r.get("status") == "ok") / len(rows) if rows else 0.0
        ),
    }


def decide(strata_tables, corr):
    """Workload-scoped decision; not universal dominance."""
    if corr.get("n_mismatch_trace_reps"):
        return {
            "decision": "FAIL_CLOSED_CORRECTNESS",
            "rationale": "Threshold mismatches across methods; no performance claim.",
        }
    if corr.get("n_failed"):
        return {
            "decision": "INCOMPLETE_OR_FAIL_CLOSED",
            "rationale": "Non-ok worker outcomes remain; deposit partial evidence only.",
        }
    strong = []
    weak = []
    losses = []
    for tab in strata_tables:
        st = tab["stratum"]
        ratios = tab["median_ratio_baseline_over_index"]
        wins = tab["wins_baseline_slower"]
        # Advantage vs demand + selective on majority of traces
        vs_demand = ratios.get("demand-maintained") or 0
        vs_sel = ratios.get("selective-demand") or 0
        vs_rebuild = ratios.get("index-rebuild") or 0
        vs_snap = ratios.get("snapshot-cache") or 0
        n = tab["n_traces"]
        if n >= 4 and vs_demand >= 1.5 and wins["demand-maintained"]["wins"] >= max(4, n - 1):
            strong.append(f"{st}: median ≥{vs_demand:.2f}× vs demand-maintained")
        if n >= 4 and vs_sel >= 1.2 and wins["selective-demand"]["wins"] >= max(4, (2 * n) // 3):
            strong.append(f"{st}: median ≥{vs_sel:.2f}× vs selective-demand")
        if vs_rebuild < 1.0:
            losses.append(f"{st}: rebuild faster (median ratio {vs_rebuild:.3f})")
        if vs_snap < 1.0:
            losses.append(f"{st}: corrected snapshot-cache faster (median ratio {vs_snap:.3f})")
        if vs_rebuild < 1.1 and vs_sel < 1.1:
            weak.append(st)
    if strong and not (len(losses) >= len(strong) and not strong):
        decision = "POSITIVE_SCOPED"
        rationale = (
            "Exact index shows multi-trace advantage on named strata against listed baselines; "
            "not universal. Losses/ties retained."
        )
    elif losses and not strong:
        decision = "NEGATIVE_OR_NARROW"
        rationale = (
            "Corrected strong baselines eliminate or reverse the index advantage on "
            "completed strata; narrow or withdraw speedup claims."
        )
    else:
        decision = "MIXED_SCOPED"
        rationale = "Mixed wins and losses across strata; publish workload-scoped characterization only."
    return {
        "decision": decision,
        "rationale": rationale,
        "strong_strata": strong,
        "weak_or_tied_strata": weak,
        "losses": losses,
        "limitations": [
            "Principal units are independent traces (n=6/stratum target), not timing reps.",
            "Two timing repetitions only; uncertainty remains large.",
            "Casablanca primary; InTAS is compact matched panel, not isolated confirmatory.",
            "Snapshot comparator uses fair scenario digests; retain if faster.",
        ],
    }


def main():
    rows = load_rows()
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    strata_tables, _ = paired_strata(rows)
    be = break_even_curves(rows)
    mem = memory_table(rows)
    corr = correctness(rows, summary)
    decision = decide(strata_tables, corr)
    intas = None
    intas_path = OUT / "intas" / "summary.json"
    if intas_path.exists():
        intas = json.loads(intas_path.read_text(encoding="utf-8"))
    app = None
    app_path = ROOT / "results" / "flagship" / "application" / "summary.json"
    if app_path.exists():
        app = json.loads(app_path.read_text(encoding="utf-8"))

    deposit = {
        "status": summary.get("status"),
        "protocol_sha256": summary.get("protocol_sha256"),
        "implementation_commit": summary.get("implementation_commit"),
        "correctness": corr,
        "strata_tables": strata_tables,
        "break_even_prefix_curves": be,
        "memory_rows": mem,
        "intas_panel": intas,
        "application_summary": app,
        "scientific_decision": decision,
    }
    (OUT / "ANALYSIS.json").write_text(json.dumps(deposit, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Flagship Phase 2 — scientific decision",
        "",
        f"**Decision:** `{decision['decision']}`",
        "",
        decision["rationale"],
        "",
        "## Correctness",
        "",
        f"- Rows ok: {corr['n_ok']}/{corr['n_rows']} (completion {corr['completion_rate']:.3f})",
        f"- Threshold mismatches (trace,rep): {corr['n_mismatch_trace_reps']}",
        f"- Failed workers: {corr['n_failed']}",
        "",
        "## Per-stratum median paired ratios (baseline / index-topk)",
        "",
        "| Stratum | n | index ms | rebuild | demand | selective | snapshot | fastest/index |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for t in strata_tables:
        r = t["median_ratio_baseline_over_index"]

        def fmt(x):
            return "—" if x is None else f"{x:.3f}"

        lines.append(
            f"| {t['stratum']} | {t['n_traces']} | {fmt(t['median_index_ms'])} | "
            f"{fmt(r.get('index-rebuild'))} | {fmt(r.get('demand-maintained'))} | "
            f"{fmt(r.get('selective-demand'))} | {fmt(r.get('snapshot-cache'))} | "
            f"{fmt(t.get('median_fastest_baseline_over_index'))} |"
        )
    lines += [
        "",
        "## Strong / loss notes",
        "",
    ]
    for s in decision.get("strong_strata") or ["(none)"]:
        lines.append(f"- strong: {s}")
    for s in decision.get("losses") or ["(none)"]:
        lines.append(f"- loss: {s}")
    lines += [
        "",
        "## Limitations",
        "",
    ]
    for lim in decision["limitations"]:
        lines.append(f"- {lim}")
    lines += [
        "",
        "## Side panels",
        "",
        f"- InTAS: `{intas.get('status') if intas else 'missing'}` "
        f"({intas.get('disclosure','')[:80] if intas else ''})",
        f"- Application: deposited under `results/flagship/application/`",
        "",
        "STOP after Phase 2 — await independent scientific review. No Phase 3 manuscript.",
        "",
    ]
    (OUT / "SCIENTIFIC_DECISION.md").write_text("\n".join(lines), encoding="utf-8")

    # Comparative markdown table
    (OUT / "T_confirmatory_ratios.md").write_text("\n".join(lines[lines.index("## Per-stratum median paired ratios (baseline / index-topk)"):lines.index("## Strong / loss notes")] ) + "\n", encoding="utf-8")
    print(json.dumps({"decision": decision["decision"], "n_ok": corr["n_ok"], "strata": len(strata_tables)}, indent=2))


if __name__ == "__main__":
    main()
