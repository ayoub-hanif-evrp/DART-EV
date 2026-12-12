"""Fair matched-service smoke harness for STEP 04 baselines.

Includes original uniform-grid Index (repair), full rebuild, sparse all-site,
DemandDrivenBackward, ForwardModel, selective demand cache, and bounded
snapshot cache. Classic single-destination A* is scoped out of equivalent
``rank_thresholds`` service — see ``docs/research_v2/BASELINE_HARNESS.md``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.incremental.index import Index
from dart_ev.incremental.reference import full_direct
from dart_ev.realism.benchmark_boundaries import COMPONENTS, CostRecord


METHOD_IDS = (
    "index-topk",
    "index-rebuild",
    "index-allsite",
    "demand-driven",
    "forward",
    "selective-demand",
    "snapshot-cache",
)

HARNESS_COMPONENTS = COMPONENTS + (
    "dependency_invalidation_ms",
    "digest_generation_ms",
    "cache_lookup_ms",
    "certificate_validation_ms",
)


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def _normalize(rows):
    return sorted(
        ({"site": int(r["site"]), "threshold_wh": int(r["threshold_wh"])} for r in rows),
        key=lambda r: (r["threshold_wh"], r["site"]),
    )


def _threshold_values(rows):
    return [r["threshold_wh"] for r in rows]


def _reference_values(graph, source, k):
    direct = full_direct(graph)[source]
    ranked = sorted(direct.items(), key=lambda kv: (kv[1], kv[0]))[:k]
    return [value for _, value in ranked]


@dataclass
class MethodState:
    method: str
    index: object | None = None
    demand: object | None = None
    forward: object | None = None
    selective: SelectiveDemandCache | None = None
    snapshot: BoundedSnapshotCache | None = None
    prep_ms: float = 0.0


@dataclass
class HarnessResult:
    ok: bool
    mismatches: list = field(default_factory=list)
    failures: list = field(default_factory=list)
    records: list = field(default_factory=list)
    paired_ratios: dict = field(default_factory=dict)
    environment: dict = field(default_factory=dict)
    method_order: list = field(default_factory=list)


def _prepare(method, graph, k, snapshot_budget):
    started = perf_counter_ns()
    state = MethodState(method=method)
    if method == "index-topk":
        state.index = Index(graph, k, all_sites=False)
    elif method == "index-rebuild":
        state.index = Index(graph, k, all_sites=False)
    elif method == "index-allsite":
        state.index = Index(graph, k, all_sites=True)
    elif method == "demand-driven":
        state.demand = DemandDrivenBackward(graph, k)
    elif method == "forward":
        state.forward = ForwardModel(graph)
    elif method == "selective-demand":
        state.selective = SelectiveDemandCache(graph, k)
    elif method == "snapshot-cache":
        state.snapshot = BoundedSnapshotCache(max_entries=snapshot_budget)
    else:
        raise ValueError(f"unknown method {method}")
    state.prep_ms = _ms(started)
    return state


def _query(state, graph, source, k):
    components = {name: 0.0 for name in HARNESS_COMPONENTS}
    components["solver_preparation_or_repair_ms"] = state.prep_ms
    started = perf_counter_ns()
    if state.index is not None:
        labels = state.index.labels(source)
        rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
        components["threshold_evaluation_ms"] = _ms(started)
    elif state.demand is not None:
        labels = state.demand.labels(source)
        rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
        components["threshold_evaluation_ms"] = _ms(started)
    elif state.forward is not None:
        ranked = state.forward.rank_thresholds(source, k, witnesses=False)
        rows = [{"site": r["site"], "threshold_wh": r["threshold_wh"]} for r in ranked]
        components["threshold_evaluation_ms"] = _ms(started)
    elif state.selective is not None:
        labels = state.selective.labels(source)
        rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
        components["threshold_evaluation_ms"] = _ms(started)
        components["dependency_invalidation_ms"] = state.selective.costs.observe_ms
    elif state.snapshot is not None:
        before = state.snapshot.costs
        digest_before, lookup_before = before.digest_ms, before.lookup_ms
        rows, _ = state.snapshot.query_thresholds(graph, source, k, witnesses=False)
        components["threshold_evaluation_ms"] = _ms(started)
        components["digest_generation_ms"] = before.digest_ms - digest_before
        components["cache_lookup_ms"] = before.lookup_ms - lookup_before
    else:
        raise RuntimeError("empty method state")
    rows = _normalize(rows)
    # CostRecord requires COMPONENTS keys; extra harness keys stay on the side.
    core = {name: components.get(name, 0.0) for name in COMPONENTS}
    record = CostRecord(
        boundary="shared_preconstructed_graph",
        method=state.method,
        service="rank_thresholds",
        cold=True,
        components_ms=core,
        notes="smoke harness; certificate_validation outside timer",
    ).finalize()
    record_dict = record.to_dict()
    record_dict["harness_extra_ms"] = {
        "dependency_invalidation_ms": components["dependency_invalidation_ms"],
        "digest_generation_ms": components["digest_generation_ms"],
        "cache_lookup_ms": components["cache_lookup_ms"],
        "certificate_validation_ms": 0.0,
    }
    return rows, record_dict


def _repair_index_after_external(index, dirty):
    """Run Index repair after the harness already applied ``batch`` once.

    ``Index.apply`` mutates the graph; shared-graph multi-method smoke cannot
    call it. This mirrors the repair loop with the same dirty seed.
    """
    from heapq import heapify, heappop, heappush

    graph = index.graph
    index._revision = graph.revision
    if not dirty:
        return
    ranks = graph.rank
    queue = [ranks[state] for state in dirty]
    heapify(queue)
    touched = set(dirty)
    while queue:
        state = graph.order[heappop(queue)]
        row = index._row(state)
        previous = index.rows[state]
        index.rows[state] = row
        if row != previous:
            for predecessor in graph.predecessors[state]:
                if predecessor not in touched:
                    touched.add(predecessor)
                    heappush(queue, ranks[predecessor])


def _update(state, graph, batch, dirty):
    started = perf_counter_ns()
    if state.method == "index-topk" and state.index is not None:
        _repair_index_after_external(state.index, dirty)
        state.prep_ms = _ms(started)
    elif state.method == "index-rebuild" and state.index is not None:
        state.index = Index(graph, state.index.k, all_sites=False)
        state.prep_ms = _ms(started)
    elif state.method == "index-allsite" and state.index is not None:
        _repair_index_after_external(state.index, dirty)
        state.prep_ms = _ms(started)
    elif state.method == "demand-driven":
        # revision-wide clear happens lazily inside DemandDrivenBackward
        state.prep_ms = 0.0
    elif state.method == "forward":
        state.forward = ForwardModel(graph)
        state.prep_ms = _ms(started)
    elif state.method == "selective-demand" and state.selective is not None:
        state.selective.observe_apply(dirty, batch)
        state.prep_ms = _ms(started)
    elif state.method == "snapshot-cache" and state.snapshot is not None:
        # Digests include revision; old entries simply miss. No future fill.
        state.prep_ms = 0.0
    return _ms(started)


def validate_thresholds(graph, source, k, rows):
    expected = _reference_values(graph, source, k)
    got = _threshold_values(rows)
    if got != expected:
        return False, {"expected_values": expected, "got_values": got, "rows": rows}
    # Per-site identity may differ on ties; retained sites must match true need.
    direct = full_direct(graph)[source]
    for row in rows:
        if direct.get(row["site"]) != row["threshold_wh"]:
            return False, {"site_mismatch": row, "direct": direct.get(row["site"])}
    return True, None


def smoke_lifecycle(graph, batches, *, k=2, source=0, seed=20261212, snapshot_budget=8,
                    methods=None):
    """One tiny lifecycle: cold queries, then each batch + re-query.

    Method order is randomized once per call. Validation runs outside timed
    regions against ``full_direct``. No large campaign.
    """
    methods = list(methods or METHOD_IDS)
    rng = random.Random(seed)
    order = list(methods)
    rng.shuffle(order)

    result = HarnessResult(
        ok=True,
        environment={
            "seed": seed,
            "k": k,
            "source": source,
            "n_batches": len(batches),
            "snapshot_budget": snapshot_budget,
            "validation": "full_direct outside timer",
            "timer": "time.perf_counter_ns",
        },
        method_order=order,
    )

    states = {m: _prepare(m, graph, k, snapshot_budget) for m in order}
    # Cold queries
    cold_totals = {}
    for method in order:
        rows, record = _query(states[method], graph, source, k)
        result.records.append({"phase": "cold", "record": record})
        cold_totals[method] = record["total_ms"]
        ok, detail = validate_thresholds(graph, source, k, rows)
        if not ok:
            result.ok = False
            result.mismatches.append({"phase": "cold", "method": method, "detail": detail})

    # Revisions
    for phase_i, batch in enumerate(batches):
        dirty, _, _ = graph.apply(batch)
        for method in order:
            try:
                update_ms = _update(states[method], graph, batch, dirty)
                rows, record = _query(states[method], graph, source, k)
                record["components_ms"]["solver_preparation_or_repair_ms"] = (
                    record["components_ms"].get("solver_preparation_or_repair_ms", 0.0) + update_ms
                )
                # Re-finalize total with mutated component (CostRecord already finalized).
                record["total_ms"] = round(
                    sum(float(record["components_ms"][name]) for name in COMPONENTS), 6
                )
                result.records.append({
                    "phase": f"revision-{phase_i}",
                    "update_ms": update_ms,
                    "record": record,
                })
                ok, detail = validate_thresholds(graph, source, k, rows)
                if not ok:
                    result.ok = False
                    result.mismatches.append({
                        "phase": f"revision-{phase_i}",
                        "method": method,
                        "detail": detail,
                    })
            except Exception as exc:  # noqa: BLE001 — harness must keep failures
                result.ok = False
                result.failures.append({
                    "phase": f"revision-{phase_i}",
                    "method": method,
                    "error": repr(exc),
                })

    dart = cold_totals.get("index-topk")
    if dart and dart > 0:
        result.paired_ratios = {
            method: (cold_totals[method] / dart)
            for method in cold_totals
            if method != "index-topk"
        }
    return result
