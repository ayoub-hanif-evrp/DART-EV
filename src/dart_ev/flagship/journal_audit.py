"""Offline reconstruction of historical flagship evidence (no Casablanca archive)."""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "snapshot-cache",
]
HISTORICAL_TARGETS = {
    "nonrepeating_local": {"fastest": 1.595, "wins": 5, "n": 6, "changes": 110, "nominal": 600},
    "repeating_local": {"fastest": 0.998, "wins": 3, "n": 6, "changes": 0, "nominal": 600},
    "mixed_local_broad": {"fastest": 0.768, "wins": 0, "n": 6, "changes": 300, "nominal": 600},
    "short_reopen_noop": {"fastest": 1.008, "wins": 4, "n": 6, "changes": 0, "nominal": 120},
    "origin_sensitivity": {"fastest": 1.080, "wins": 5, "n": 6, "changes": 50, "nominal": 300},
}
READER_STRATUM = {
    "nonrepeating_local": "cyclic local",
    "repeating_local": "repeating local",
    "mixed_local_broad": "mixed local/broad",
    "short_reopen_noop": "short reopen/noop",
    "origin_sensitivity": "origin sensitivity",
}


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _fail(errors, msg):
    errors.append(msg)


def audit_offline() -> dict:
    errors = []
    notes = []
    protocol = _read_json(ROOT / "configs/flagship/confirmatory_phase2.yaml")
    traces = _read_json(ROOT / "configs/flagship/holdout_traces_phase2.json")
    rows_path = ROOT / "results/flagship/confirmatory/rows.jsonl"
    rows = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    expected_keys = []
    for trace in traces:
        for method in protocol["methods"]:
            for rep in range(int(protocol["timing_repeats"])):
                expected_keys.append((trace["trace_id"], method, rep))
    if len(rows) != 300:
        _fail(errors, f"expected 300 timing rows, found {len(rows)}")
    got_keys = [(r.get("trace_id"), r.get("method"), r.get("timing_repeat")) for r in rows]
    if len(got_keys) != len(set(got_keys)):
        _fail(errors, "duplicate timing keys")
    missing = [k for k in expected_keys if k not in set(got_keys)]
    extra = [k for k in got_keys if k not in set(expected_keys)]
    if missing:
        _fail(errors, f"missing timing keys: {missing[:8]}")
    if extra:
        _fail(errors, f"extra timing keys: {extra[:8]}")

    trace_by_id = {t["trace_id"]: t for t in traces}
    ids = [t["trace_id"] for t in traces]
    if len(ids) != len(set(ids)):
        _fail(errors, "duplicate holdout trace IDs")

    life_ok = 0
    for row in rows:
        if row.get("status") != "ok":
            _fail(errors, f"non-ok timing row {row.get('trace_id')} {row.get('method')}")
            continue
        life = row.get("lifecycle_ms")
        if not isinstance(life, (int, float)) or life <= 0:
            _fail(errors, f"non-positive lifecycle {row.get('trace_id')}")
            continue
        summed = round(row["cold_ms"] + row["update_ms"] + row["query_ms"], 3)
        if abs(summed - row["lifecycle_ms"]) > 0.002:
            _fail(errors, f"lifecycle arithmetic {row['trace_id']} {row['method']}")
        prefixes = row.get("prefixes") or []
        last = None
        for item in prefixes:
            val = item["lifecycle_ms"]
            if last is not None and val + 1e-9 < last:
                _fail(errors, f"non-monotone prefix {row['trace_id']} {row['method']}")
            last = val
        if prefixes and abs(prefixes[-1]["lifecycle_ms"] - row["lifecycle_ms"]) > 0.002:
            _fail(errors, f"final prefix != lifecycle {row['trace_id']} {row['method']}")
        cold = row.get("thresholds_cold") or {}
        final = row.get("thresholds_final") or {}
        if set(cold) != set(final):
            _fail(errors, f"origin set drift {row['trace_id']} {row['method']}")
        for origin, vals in cold.items():
            if not isinstance(vals, list):
                _fail(errors, "cold thresholds not lists")
        life_ok += 1

    # Endpoint cross-method agreement
    by_tr = defaultdict(list)
    for row in rows:
        if row.get("status") == "ok":
            by_tr[(row["trace_id"], row["timing_repeat"])].append(row)
    endpoint_mismatch = 0
    for key, group in by_tr.items():
        ref = next(r for r in group if r["method"] == "index-rebuild")
        for row in group:
            if row["thresholds_final"] != ref["thresholds_final"] or row["thresholds_cold"] != ref["thresholds_cold"]:
                endpoint_mismatch += 1
                _fail(errors, f"endpoint mismatch {key} {row['method']}")

    # Characterization reconstruction
    char_dir = ROOT / "results/flagship/evidence_closure/characterization"
    digest_dir = ROOT / "results/flagship/evidence_closure/digest_sequences"
    chars = {}
    change_by_stratum = defaultdict(int)
    nominal_by_stratum = defaultdict(int)
    mixed_collisions = []
    for trace in traces:
        path = char_dir / f"{trace['trace_id']}.json"
        if not path.is_file():
            _fail(errors, f"missing characterization {trace['trace_id']}")
            continue
        payload = _read_json(path)
        chars[trace["trace_id"]] = payload
        n = int(trace["revisions"])
        if payload.get("nominal_revisions") != n:
            _fail(errors, f"characterization length {trace['trace_id']}")
        per = payload.get("per_revision") or []
        if len(per) != n:
            _fail(errors, f"per_revision length {trace['trace_id']} {len(per)} != {n}")
        changes = sum(
            1 for rev in per
            if (rev.get("changed_arcs") or 0) > 0 or (rev.get("changed_terminals") or 0) > 0
        )
        if changes != payload.get("revisions_with_arc_or_terminal_change"):
            _fail(errors, f"change-count drift {trace['trace_id']}")
        change_by_stratum[trace["stratum"]] += changes
        nominal_by_stratum[trace["stratum"]] += n
        by_key = defaultdict(set)
        for rev in per:
            by_key[rev["scenario_key"]].add(rev.get("graph_digest"))
        coll = [(k, sorted(v)) for k, v in by_key.items() if len(v) > 1]
        if coll:
            mixed_collisions.append({"trace_id": trace["trace_id"], "n_keys": len(coll),
                                     "multiplicities": [len(v) for _, v in coll]})

    # Digest sequences: positional, length vs schedule
    digest_phase_counts = {m: 0 for m in METHODS}
    unresolved_intermediate = (
        "Archived digest sequences are positional lists of SHA-256 threshold "
        "digests. Intermediate threshold vectors themselves were not deposited, "
        "so per-phase numeric ranks cannot be recovered from digests alone."
    )
    for trace in traces:
        path = digest_dir / f"{trace['trace_id']}.json"
        if not path.is_file():
            _fail(errors, f"missing digest sequence {trace['trace_id']}")
            continue
        payload = _read_json(path)
        seqs = payload.get("digest_sequences") or {}
        expect_len = 1 + int(trace["revisions"])
        for method in METHODS:
            seq = seqs.get(method)
            if not isinstance(seq, list):
                _fail(errors, f"missing method digest {trace['trace_id']} {method}")
                continue
            if len(seq) != expect_len:
                _fail(errors, f"digest length {trace['trace_id']} {method} {len(seq)} != {expect_len}")
            digest_phase_counts[method] += len(seq)
            # zip-safe: compare all methods pairwise without silent truncation
        lengths = [len(seqs.get(m) or []) for m in METHODS]
        if len(set(lengths)) != 1:
            _fail(errors, f"unequal digest lengths {trace['trace_id']}")
        else:
            for i in range(lengths[0]):
                vals = [seqs[m][i] for m in METHODS]
                if len(set(vals)) != 1:
                    _fail(errors, f"phase digest mismatch {trace['trace_id']} phase {i}")

    for method, count in digest_phase_counts.items():
        if count != 2250:
            _fail(errors, f"digest phases for {method}: {count} != 2250")

    # Paired fastest-competitor statistics
    life = defaultdict(list)
    for row in rows:
        if row.get("status") == "ok":
            life[(row["stratum"], row["trace_id"], row["method"])].append(row["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}
    strata_stats = []
    per_trace = []
    for stratum in sorted({t["stratum"] for t in traces}):
        tids = [t["trace_id"] for t in traces if t["stratum"] == stratum]
        ratios = []
        wins = 0
        ties = 0
        losses = 0
        named = {m: [] for m in METHODS if m != "index-topk"}
        for tid in tids:
            t_idx = life_med[(stratum, tid, "index-topk")]
            others = {m: life_med[(stratum, tid, m)] for m in METHODS if m != "index-topk"}
            fastest_m = min(others, key=others.get)
            fastest = others[fastest_m]
            ratio = fastest / t_idx
            ratios.append(ratio)
            if fastest > t_idx:
                wins += 1
            elif fastest < t_idx:
                losses += 1
            else:
                ties += 1
            for m, val in others.items():
                named[m].append(val / t_idx)
            per_trace.append({
                "stratum": stratum,
                "reader_label": READER_STRATUM[stratum],
                "trace_id": tid,
                "index_ms": t_idx,
                "fastest_method": fastest_m,
                "fastest_ms": fastest,
                "fastest_over_index": ratio,
                "named_ratios": {m: others[m] / t_idx for m in others},
                "method_ms": {m: life_med[(stratum, tid, m)] for m in METHODS},
            })
        med = statistics.median(ratios)
        target = HISTORICAL_TARGETS[stratum]
        if abs(med - target["fastest"]) > 0.0015:
            _fail(errors, f"fastest median regression {stratum}: {med} vs {target['fastest']}")
        if wins != target["wins"]:
            _fail(errors, f"win-count regression {stratum}: {wins} vs {target['wins']}")
        if change_by_stratum[stratum] != target["changes"] or nominal_by_stratum[stratum] != target["nominal"]:
            _fail(errors, (
                f"change-count regression {stratum}: "
                f"{change_by_stratum[stratum]}/{nominal_by_stratum[stratum]} vs "
                f"{target['changes']}/{target['nominal']}"
            ))
        strata_stats.append({
            "stratum": stratum,
            "reader_label": READER_STRATUM[stratum],
            "n": len(tids),
            "median_fastest_over_index": med,
            "wins": wins,
            "ties": ties,
            "losses": losses,
            "median_named": {m: statistics.median(v) for m, v in named.items()},
            "range_fastest": [min(ratios), max(ratios)],
            "arc_or_terminal_changes": change_by_stratum[stratum],
            "nominal_revisions": nominal_by_stratum[stratum],
        })

    # Parameter-key diversity
    diversity = {}
    for stratum in sorted({t["stratum"] for t in traces}):
        keys = []
        for t in traces:
            if t["stratum"] != stratum:
                continue
            keys.append((t["pattern"], t["corridor"], t["restriction_duration_s"],
                         t["restriction_speed"], t["origins"], tuple(t.get("conditions") or [])))
        diversity[stratum] = {
            "n_ids": len(keys),
            "n_distinct_param_keys": len(set(keys)),
            "duplicate_groups": [
                [t["trace_id"] for t in traces if t["stratum"] == stratum and
                 (t["pattern"], t["corridor"], t["restriction_duration_s"], t["restriction_speed"],
                  t["origins"], tuple(t.get("conditions") or [])) == key]
                for key in set(keys) if keys.count(key) > 1
            ],
        }

    # Application reconstruction (archived rows; do not rewrite archive)
    app_rows = _read_json(ROOT / "results/flagship/application/rows.json")
    app_summary = _read_json(ROOT / "results/flagship/application/summary.json")
    if len(app_rows) != 64:
        _fail(errors, f"application rows {len(app_rows)} != 64")
    origins = sorted({r["source"] for r in app_rows})
    if len(origins) != 8:
        _fail(errors, f"application origins {len(origins)} != 8")
    rush = [r for r in app_rows if r["scenario"] == "rush_hour" and r["k"] == 1 and r["f"] == 1]
    finite = sorted(r["Delta_R"] for r in rush if r.get("Delta_R") is not None)
    if finite != [634, 1834, 1985, 2484]:
        _fail(errors, f"unexpected finite rush premiums {finite}")
    corrected_median = statistics.median(finite) if finite else None
    archived_median = app_summary.get("rush_k1_f1_finite_premiums", {}).get("median")
    if archived_median != 1985:
        notes.append(f"archived application median is {archived_median}, expected historical 1985")
    ticks_per_wh = 10
    wh_median = None if corrected_median is None else corrected_median / ticks_per_wh

    # Compression summary
    comp = _read_json(ROOT / "results/v2/baseline_corrected/compression_300s.json")
    expected_red = {3: 0.0, 10: 0.1476, 25: 0.3797, 50: 0.6356, 100: 0.7876}
    compression_rows = []
    for s, exp in expected_red.items():
        block = comp["by_S"][str(s)]
        got = block["label_reduction_median_of_placement_medians"]
        if abs(got - exp) > 0.0006:
            _fail(errors, f"compression S={s}: {got} vs {exp}")
        compression_rows.append({
            "S": s,
            "reduction": got,
            "hypothetical_sites": block["hypothetical_sites"],
            "n_placements": block["n_placements"],
            "summary_only": not block.get("per_state_Lk_identity_verifiable_from_deposit"),
        })

    nonrep_changes = [
        chars[t["trace_id"]]["revisions_with_arc_or_terminal_change"]
        for t in traces if t["stratum"] == "nonrepeating_local"
    ]
    if nonrep_changes != [44, 0, 0, 33, 0, 33]:
        _fail(errors, f"cyclic-local change vector {nonrep_changes}")

    n_collision_groups = sum(item["n_keys"] for item in mixed_collisions)
    if n_collision_groups != 12:
        notes.append(f"mixed scenario/graph collision groups observed {n_collision_groups}, prompt expected 12")

    report = {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "notes": notes + [unresolved_intermediate],
        "timing_rows": len(rows),
        "endpoint_mismatch_groups": endpoint_mismatch,
        "digest_phases_per_method": digest_phase_counts,
        "strata": strata_stats,
        "per_trace": per_trace,
        "diversity": diversity,
        "cyclic_local_change_counts": nonrep_changes,
        "mixed_scenario_graph_collisions": mixed_collisions,
        "application": {
            "n_rows": len(app_rows),
            "n_origins": len(origins),
            "rush_k1_f1_finite_ticks": finite,
            "archived_upper_middle_median_ticks": archived_median,
            "corrected_median_ticks": corrected_median,
            "corrected_median_wh": wh_median,
            "insufficient_origins": sum(1 for r in rush if r["status"] == "insufficient_sites"),
            "ticks_per_wh": ticks_per_wh,
            "inventory": app_summary.get("placement"),
        },
        "compression_300s": compression_rows,
        "reader_stratum_map": READER_STRATUM,
        "historical_timing_caveat": (
            "Historical non-index cold timers stop before solver/cache construction; "
            "index queries use an inner timer. Prospective runs use outer timers."
        ),
        "provenance_caveat": (
            "Phase 2 rows stamp f8e0fd9; clean restart executed a repaired uncommitted tree. "
            "Configured worker timeout 180 s; operational floor 600 s."
        ),
    }
    return report
