"""Offline validation_v1 recomputation and fail-closed campaign verification."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from dart_ev.flagship.io_lf import sha256_file, sha256_lf_normalized

ROOT = Path(__file__).resolve().parents[3]
V1_CFG = ROOT / "configs" / "flagship" / "validation_v1"
V1_RUN = ROOT / "results" / "flagship" / "validation_v1" / "run_validation_v1_fair"
V1_METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "snapshot-cache",
]


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_rows(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def digest_thresholds(thresholds: dict) -> str:
    blob = json.dumps(
        {str(o): list(v) for o, v in sorted(thresholds.items(), key=lambda x: str(x[0]))},
        separators=(",", ":"),
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def _finite_positive(value) -> bool:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(number) and number > 0


def verify_campaign_rows(
    rows,
    *,
    jobs,
    traces,
    methods_for_trace,
    expected_revisions,
    require_complete: bool = True,
):
    """Fail closed on missing, duplicate, truncated, or inconsistent campaign rows."""
    errors = []
    unresolved = []
    expected_keys = [(j["trace_id"], j["method"], int(j["timing_repeat"])) for j in jobs]
    expected_multiset = Counter(expected_keys)
    observed_keys = []
    by_key = {}
    for i, row in enumerate(rows):
        status = row.get("status")
        if status is None:
            errors.append(f"row {i} missing status")
            continue
        if status != "ok":
            if require_complete:
                errors.append(f"non-ok status {status} for {row.get('trace_id')} {row.get('method')}")
            continue
        key = (row.get("trace_id"), row.get("method"), row.get("timing_repeat"))
        if None in key:
            errors.append(f"row {i} missing identity")
            continue
        observed_keys.append(key)
        if key in by_key:
            errors.append(f"duplicate key {key}")
        by_key[key] = row
    observed_multiset = Counter(observed_keys)
    if require_complete and observed_multiset != expected_multiset:
        missing = list((expected_multiset - observed_multiset).elements())
        extra = list((observed_multiset - expected_multiset).elements())
        if missing:
            errors.append(f"missing jobs {missing[:8]} count={len(missing)}")
        if extra:
            errors.append(f"unexpected jobs {extra[:8]} count={len(extra)}")

    trace_map = {t["trace_id"]: t for t in traces}
    groups = defaultdict(list)
    for key, row in by_key.items():
        tid, method, rep = key
        trace = trace_map.get(tid)
        if trace is None:
            errors.append(f"unknown trace {tid}")
            continue
        allowed = methods_for_trace(trace)
        if method not in allowed:
            errors.append(f"unexpected method {method} on {tid}")
        n_rev = expected_revisions(trace)
        digests = row.get("phase_digests")
        if not isinstance(digests, list) or len(digests) != n_rev + 1:
            errors.append(f"phase length {tid} {method} r{rep}: {None if digests is None else len(digests)} != {n_rev + 1}")
        cold = row.get("thresholds_cold")
        final = row.get("thresholds_final")
        if not isinstance(cold, dict) or not isinstance(final, dict):
            errors.append(f"missing endpoints {tid} {method} r{rep}")
        else:
            if digests and digest_thresholds(cold) != digests[0]:
                errors.append(f"cold hash mismatch {tid} {method} r{rep}")
            if digests and digest_thresholds(final) != digests[-1]:
                errors.append(f"final hash mismatch {tid} {method} r{rep}")
        for field in ("cold_ms", "update_ms", "query_ms", "lifecycle_ms"):
            if field == "update_ms" or field == "query_ms":
                try:
                    value = float(row.get(field))
                except (TypeError, ValueError):
                    errors.append(f"non-numeric {field} {tid} {method}")
                    continue
                if not math.isfinite(value) or value < 0:
                    errors.append(f"invalid {field} {tid} {method}: {row.get(field)}")
            elif not _finite_positive(row.get(field)):
                errors.append(f"non-positive {field} {tid} {method}: {row.get(field)}")
        try:
            parts = float(row["cold_ms"]) + float(row["update_ms"]) + float(row["query_ms"])
            if abs(parts - float(row["lifecycle_ms"])) > 0.02:
                errors.append(f"component sum mismatch {tid} {method} r{rep}")
        except (KeyError, TypeError, ValueError):
            errors.append(f"component fields missing {tid} {method} r{rep}")
        prefixes = row.get("prefixes") or []
        marks = [p.get("prefix") for p in prefixes]
        expected_marks = [m for m in (1, 5, 10, 25, 50, 100) if m <= n_rev]
        if n_rev not in expected_marks:
            expected_marks.append(n_rev)
        if marks != expected_marks:
            errors.append(f"prefix marks {tid} {method} r{rep}: {marks} != {expected_marks}")
        life_vals = [p.get("lifecycle_ms") for p in prefixes]
        if any(not _finite_positive(v) for v in life_vals):
            errors.append(f"non-positive prefix {tid} {method} r{rep}")
        if life_vals and any(life_vals[i] > life_vals[i + 1] + 1e-9 for i in range(len(life_vals) - 1)):
            errors.append(f"non-monotone prefixes {tid} {method} r{rep}")
        groups[(tid, rep)].append(row)

    for (tid, rep), grp in groups.items():
        trace = trace_map.get(tid)
        if trace is None:
            continue
        allowed = methods_for_trace(trace)
        present = {r["method"] for r in grp}
        if require_complete and present != set(allowed):
            errors.append(f"incomplete competitor set {tid} r{rep}: {sorted(present)}")
            continue
        ref = next((r for r in grp if r["method"] == "index-rebuild"), None)
        if ref is None:
            errors.append(f"missing rebuild reference {tid} r{rep}")
            continue
        for row in grp:
            if row.get("phase_digests") != ref.get("phase_digests"):
                errors.append(f"digest mismatch {tid} {row['method']} r{rep}")
            if row.get("thresholds_final") != ref.get("thresholds_final"):
                errors.append(f"final threshold mismatch {tid} {row['method']} r{rep}")
            if row.get("thresholds_cold") != ref.get("thresholds_cold"):
                errors.append(f"cold threshold mismatch {tid} {row['method']} r{rep}")

    by_trace_method = defaultdict(list)
    for row in by_key.values():
        by_trace_method[(row["trace_id"], row["method"])].append(row)
    for (tid, method), grp in by_trace_method.items():
        digests = [tuple(r.get("phase_digests") or []) for r in grp]
        if len(set(digests)) > 1:
            errors.append(f"repeat digest inconsistency {tid} {method}")

    status = "VERIFIED" if not errors else "FAILED"
    if unresolved and status == "VERIFIED":
        status = "UNRESOLVED"
    return {
        "status": status,
        "errors": errors,
        "unresolved": unresolved,
        "n_rows": len(rows),
        "n_ok": sum(1 for r in rows if r.get("status") == "ok"),
        "n_expected_jobs": len(jobs),
        "n_groups": len(groups),
    }


def _v1_methods_for_trace(trace):
    if trace.get("role") == "sensitivity":
        return ["index-topk", "index-rebuild"]
    return list(V1_METHODS)


def _v1_revisions(trace):
    return int(trace.get("revisions") or len(trace.get("events") or []))


def recompute_v1_primary(rows, traces):
    ok = [r for r in rows if r.get("status") == "ok"]
    life = defaultdict(list)
    for row in ok:
        life[(row["trace_id"], row["method"])].append(row["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}
    trace_map = {t["trace_id"]: t for t in traces}
    per_trace = []
    for tid in sorted({r["trace_id"] for r in ok if r.get("family") == "unique_local"}):
        if (tid, "index-topk") not in life_med:
            continue
        methods = _v1_methods_for_trace(trace_map[tid])
        if any((tid, m) not in life_med for m in methods):
            continue
        t_idx = life_med[(tid, "index-topk")]
        others = {m: life_med[(tid, m)] for m in methods if m != "index-topk"}
        fastest_m = min(others, key=others.get)
        per_trace.append({
            "trace_id": tid,
            "edge": trace_map[tid].get("eligible_edge"),
            "origins": trace_map[tid].get("origins"),
            "index_ms": t_idx,
            "fastest_method": fastest_m,
            "fastest_over_index": others[fastest_m] / t_idx,
            "named": {m: others[m] / t_idx for m in others},
        })
    ratios = [p["fastest_over_index"] for p in per_trace]
    return per_trace, ratios


def paired_v1_sensitivity(per_trace):
    by_id = {p["trace_id"]: p for p in per_trace}
    ids = [f"val1-primary-{i:02d}" for i in range(16)]
    pair_rows = []
    pair_medians = []
    for g in range(8):
        drop = {ids[g], ids[g + 8]}
        rest = [by_id[i]["fastest_over_index"] for i in ids if i not in drop]
        med = statistics.median(rest)
        pair_medians.append(med)
        pair_rows.append({
            "group": g,
            "dropped": sorted(drop),
            "median_remaining": med,
            "n_remaining": len(rest),
        })
    edge_rows = []
    edge_medians = []
    edges = sorted({by_id[i]["edge"] for i in ids})
    for edge in edges:
        rest = [by_id[i]["fastest_over_index"] for i in ids if by_id[i]["edge"] != edge]
        med = statistics.median(rest)
        edge_medians.append(med)
        edge_rows.append({
            "left_out_edge": edge,
            "median_remaining": med,
            "n_remaining": len(rest),
            "remaining_ids": [i for i in ids if by_id[i]["edge"] != edge],
        })
    return {
        "leave_one_pair_out": pair_rows,
        "leave_one_pair_out_median_range": [min(pair_medians), max(pair_medians)],
        "leave_one_edge_out": edge_rows,
        "leave_one_edge_out_median_range": [min(edge_medians), max(edge_medians)],
    }


def v1_effectiveness(rows):
    primary = []
    for i in range(16):
        tid = f"val1-primary-{i:02d}"
        hit = next(r for r in rows if r["trace_id"] == tid and r["method"] == "index-topk" and r["timing_repeat"] == 0)
        n_rev = len(hit["phase_digests"]) - 1
        effective = n_rev - int(hit["work"]["noops"])
        digests = hit["phase_digests"]
        answer_changes = sum(1 for a, b in zip(digests, digests[1:]) if a != b)
        primary.append({
            "trace_id": tid,
            "nominal": n_rev,
            "effective": effective,
            "answer_changes": answer_changes,
            "noops": hit["work"]["noops"],
            "work": hit["work"],
        })
    effective = [p["effective"] for p in primary]
    return {
        "primary": primary,
        "effective_sum": sum(effective),
        "nominal_sum": sum(p["nominal"] for p in primary),
        "median_effective": statistics.median(effective),
        "n_ge_50": sum(1 for e in effective if e >= 50),
        "answer_changes_sum": sum(p["answer_changes"] for p in primary),
        "superseded_claims": {
            "old_effectiveness_md_median_51": "superseded; worker no-op median is 38.5",
            "old_effectiveness_md_9_of_16": "superseded; 8/16 traces reach >=50",
            "old_claim_map_9_of_16": "superseded",
        },
    }


def v1_replication(rows, traces):
    trace_map = {t["trace_id"]: t for t in traces}
    groups = []
    for i in range(8):
        a, b = f"val1-primary-{i:02d}", f"val1-primary-{i + 8:02d}"
        ra = next(r for r in rows if r["trace_id"] == a and r["method"] == "index-topk" and r["timing_repeat"] == 0)
        rb = next(r for r in rows if r["trace_id"] == b and r["method"] == "index-topk" and r["timing_repeat"] == 0)
        groups.append({
            "pair": [a, b],
            "same_origins": trace_map[a]["origins"] == trace_map[b]["origins"],
            "same_edge": trace_map[a].get("eligible_edge") == trace_map[b].get("eligible_edge"),
            "same_events": trace_map[a]["events"] == trace_map[b]["events"],
            "same_answer_digests": ra["phase_digests"] == rb["phase_digests"],
            "same_work": ra["work"] == rb["work"],
            "edge": trace_map[a].get("eligible_edge"),
            "graphs_compared": False,
            "graph_note": "Identical answer digests and work counters do not prove identical graphs.",
        })
    return groups


def hash_diagnosis():
    manifest = _read_json(V1_CFG / "manifest.json")
    provenance = _read_json(V1_RUN / "provenance.json")
    files = [
        "src/dart_ev/flagship/validation_campaign.py",
        "src/dart_ev/flagship/independent_forward.py",
    ]
    code = []
    reviewed = "17c7933507960e48b5439b9f9d7beccdaae1c7e0"
    for rel in files:
        current = sha256_file(ROOT / rel)
        freeze = manifest["source"]["files"][rel]
        executed = provenance["source"]["files"][rel]
        recovered = None
        try:
            blob = subprocess.check_output(["git", "show", f"{reviewed}:{rel}"], cwd=str(ROOT))
            recovered = hashlib.sha256(blob).hexdigest()
        except subprocess.CalledProcessError:
            recovered = None
        code.append({
            "file": rel,
            "freeze_sha256": freeze,
            "execution_sha256": executed,
            "current_sha256": current,
            "reviewed_commit": reviewed,
            "reviewed_commit_sha256": recovered,
            "freeze_differs_from_execution": freeze != executed,
            "current_matches_execution": current == executed,
            "executed_version_recoverable": recovered == executed or current == executed,
        })
    protocol = V1_CFG / "protocol.json"
    traces = V1_CFG / "traces.json"
    return {
        "code": code,
        "protocol_bytes_sha256": sha256_file(protocol),
        "traces_bytes_sha256": sha256_file(traces),
        "protocol_lf_sha256": sha256_lf_normalized(protocol),
        "traces_lf_sha256": sha256_lf_normalized(traces),
        "manifest_protocol_sha256": manifest["protocol_sha256"],
        "manifest_traces_sha256": manifest["traces_sha256"],
        "protocol_matches_manifest_bytes": sha256_file(protocol) == manifest["protocol_sha256"],
        "traces_matches_manifest_bytes": sha256_file(traces) == manifest["traces_sha256"],
        "protocol_has_crlf": b"\r\n" in protocol.read_bytes(),
        "traces_has_crlf": b"\r\n" in traces.read_bytes(),
        "line_ending_note": (
            "Saved v1 protocol and trace hashes match the current checkout bytes. "
            "LF-normalized digests differ from those saved hashes when the files are CRLF. "
            "This is a line-ending property, separate from the freeze/execution code-hash gap."
        ),
        "uncertainty": (
            "The freeze recorded earlier hashes than the fair execution. "
            "The executed independent_forward.py bytes remain in the current tree. "
            "The executed validation_campaign.py bytes match reviewed commit 17c7933; "
            "later verification edits change the current file and are not the timed implementation."
        ),
    }


def audit_v1_offline():
    errors = []
    protocol = _read_json(V1_CFG / "protocol.json")
    design = _read_json(V1_CFG / "traces.json")
    manifest = _read_json(V1_CFG / "manifest.json")
    rows = _read_rows(V1_RUN / "rows.jsonl")
    summary = _read_json(V1_RUN / "summary.json")
    provenance = _read_json(V1_RUN / "provenance.json")
    traces = design["traces"]
    verify = verify_campaign_rows(
        rows,
        jobs=manifest["jobs"],
        traces=traces,
        methods_for_trace=_v1_methods_for_trace,
        expected_revisions=_v1_revisions,
    )
    if verify["status"] != "VERIFIED":
        errors.extend(verify["errors"][:20])
    if len(rows) != 389 or verify["n_ok"] != 389:
        errors.append(f"coverage rows {len(rows)} ok {verify['n_ok']}")
    if verify["n_groups"] != 85:
        errors.append(f"trace-repeat groups {verify['n_groups']} != 85")
    endpoints = 0
    for row in rows:
        if row.get("status") == "ok" and row.get("thresholds_cold") is not None and row.get("thresholds_final") is not None:
            if digest_thresholds(row["thresholds_cold"]) == row["phase_digests"][0]:
                endpoints += 1
            if digest_thresholds(row["thresholds_final"]) == row["phase_digests"][-1]:
                endpoints += 1
    if endpoints != 778:
        errors.append(f"reconstructed endpoints {endpoints} != 778")
    per_trace, ratios = recompute_v1_primary(rows, traces)
    primary_median = statistics.median(ratios) if ratios else None
    wins = sum(1 for x in ratios if x > 1)
    if primary_median is None or abs(primary_median - 1.7786685839166871) > 1e-12:
        errors.append(f"primary median {primary_median}")
    if wins != 15 or len(ratios) != 16:
        errors.append(f"primary wins {wins}/{len(ratios)}")
    effectiveness = v1_effectiveness(rows)
    if effectiveness["effective_sum"] != 760 or effectiveness["median_effective"] != 38.5:
        errors.append(f"effectiveness {effectiveness['effective_sum']} median {effectiveness['median_effective']}")
    if effectiveness["n_ge_50"] != 8:
        errors.append(f"ge50 count {effectiveness['n_ge_50']}")
    if effectiveness["answer_changes_sum"] != 510:
        errors.append(f"answer changes {effectiveness['answer_changes_sum']}")
    replication = v1_replication(rows, traces)
    if not all(g["same_origins"] and g["same_edge"] and g["same_answer_digests"] and g["same_work"] for g in replication):
        errors.append("replication pair mismatch")
    sensitivity = paired_v1_sensitivity(per_trace)
    family = {f["family"]: f for f in summary.get("family_stats") or []}
    mixed = family.get("mixed_local_broad") or {}
    repeated = family.get("repeated_input") or {}
    if abs(float(mixed.get("median_fastest_over_index", 0)) - 0.8930629221636932) > 1e-12:
        errors.append("mixed median mismatch")
    if mixed.get("wins") != 0:
        errors.append("mixed wins mismatch")
    if abs(float(repeated.get("median_fastest_over_index", 0)) - 1.0857141333828282) > 1e-12:
        errors.append("repeated median mismatch")
    cache = _read_json(ROOT / "results/flagship/validation_v1/cache_sensitivity/summary.json")
    cache_ok = all(
        row.get("snapshot_costs", {}).get("hits") == 392 and row.get("snapshot_costs", {}).get("misses") == 12
        for row in cache.get("rows") or []
    )
    if not cache_ok or len(cache.get("rows") or []) != 16:
        errors.append("cache sensitivity hit/miss mismatch")
    incident = ROOT / "results/flagship/validation_v1/incident_aborted_unfair_snapshot"
    hashes = hash_diagnosis()
    high = [p for p, e in zip(per_trace, effectiveness["primary"]) if e["effective"] >= 50]
    low = [p for p, e in zip(per_trace, effectiveness["primary"]) if e["effective"] < 50]
    exploratory = {
        "note": "Exploratory split only. In v1 the four target edges separate perfectly by high versus low change frequency; effective count is confounded with road.",
        "ge_50": {"n": len(high), "median": statistics.median([p["fastest_over_index"] for p in high])},
        "lt_50": {"n": len(low), "median": statistics.median([p["fastest_over_index"] for p in low])},
    }
    report = {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "verify": verify,
        "coverage": {
            "jobs": 389,
            "ok": verify["n_ok"],
            "groups": verify["n_groups"],
            "endpoints": endpoints,
            "inventory_panel_separate": True,
            "noop_separate": True,
        },
        "primary": {
            "n": len(ratios),
            "median_fastest_over_index": primary_median,
            "wins": wins,
            "note": "Descriptive estimate for these schedules, not an independent traffic sample.",
            "per_trace": per_trace,
        },
        "effectiveness": effectiveness,
        "replication": replication,
        "sensitivity": sensitivity,
        "exploratory_effectiveness_split": exploratory,
        "controls": {
            "mixed_median": mixed.get("median_fastest_over_index"),
            "mixed_wins": mixed.get("wins"),
            "repeated_median": repeated.get("median_fastest_over_index"),
            "repeated_wins": repeated.get("wins"),
        },
        "cache_sensitivity": {
            "rows": len(cache.get("rows") or []),
            "all_392_hits_12_misses": cache_ok,
            "identifies_capacity_crossover": False,
        },
        "hashes": hashes,
        "incident_preserved": incident.is_dir(),
        "protocol_id": protocol.get("id"),
        "provenance_run_id": provenance.get("run_id"),
        "do_not_use_incident_run": True,
    }
    return report
