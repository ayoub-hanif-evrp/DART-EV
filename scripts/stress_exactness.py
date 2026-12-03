"""Long-sequence exactness stress with a compact correctness receipt.

Review step 4.  Two deterministic, seeded parts:

A. Abstract solver stress (seeds 31000-31059, fixtures.tiny): each graph
   takes 12 revisions mixing random tiny_edit batches, explicit no-op
   batches and exact reversal batches (a batch that restores the pre-edit
   arc/terminal snapshot).  After EVERY revision the repaired Index and a
   DemandDrivenBackward instance kept across all revisions must equal a
   fresh full rebuild on every state; sampled witnesses are independently
   replayed and proven minimal (site absent one tick below its threshold
   under the forward model).

B. Online discovery stress (synthetic Casablanca fixture from
   tests/test_realism.py): 40 forecast revisions cycling restrictions,
   reopenings, recent-observation and traffic-model changes.  After every
   update the migrated online index must equal a fresh rebuild of its own
   graph; every 5th update it is also reconciled against the independent
   loose-bound expansion and per-site direct inverse.  Registered vs
   active states, arc counts and per-revision latency are recorded as the
   growth evidence (no bounded-growth claim is made beyond these numbers).

Writes results/verification/correctness_receipt.json.  Exit code is
nonzero if any unexplained mismatch is found.
"""

import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from dart_ev.incremental.fixtures import tiny, tiny_edit  # noqa: E402
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel, replay_arcs  # noqa: E402
from dart_ev.incremental.graph import Arc, Batch, Graph  # noqa: E402
from dart_ev.incremental.index import Index  # noqa: E402
from dart_ev.incremental.verification import label_rows  # noqa: E402

OUT = ROOT / "results/verification/correctness_receipt.json"
SEEDS = range(31000, 31060)
REVISIONS = 12


def percentile(values, q):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def snapshot(graph):
    arcs = {arc_id: m.arc for arc_id, m in graph.arcs.items()}
    terminals = {s: frozenset(graph.terminals[s]) for s in range(len(graph.states))}
    return arcs, terminals


def reversal_batch(graph, snap_arcs, snap_terminals):
    upsert = [arc for arc_id, arc in snap_arcs.items()
              if arc_id not in graph.arcs or graph.arcs[arc_id].arc != arc]
    delete = [arc_id for arc_id in graph.arcs if arc_id not in snap_arcs]
    terminals = []
    for state in range(len(graph.states)):
        for site in snap_terminals[state] - graph.terminals[state]:
            terminals.append((state, site, True))
        for site in graph.terminals[state] - snap_terminals[state]:
            terminals.append((state, site, False))
    return Batch(tuple(upsert), tuple(delete), tuple(terminals))


def part_a():
    counters = {"graphs": 0, "revisions": 0, "batches": 0, "noop_batches": 0,
                "reversal_batches": 0, "threshold_checks": 0, "demand_checks": 0,
                "witness_replays_executed": 0, "witness_skipped_no_site": 0,
                "demand_cache_rows_max": 0}
    mismatches = []
    latencies = []

    def record(kind, seed, revision, detail):
        if len(mismatches) < 20:
            mismatches.append({"kind": kind, "seed": seed, "revision": revision,
                               "detail": str(detail)[:300]})
        counters["mismatch_total"] = counters.get("mismatch_total", 0) + 1

    for seed in SEEDS:
        rng, grid, states, arcs, terminals, allowed = tiny(seed)
        k = rng.randint(1, 4)
        graph = Graph(grid, states, arcs, terminals)
        index = Index(graph, k)
        demand = DemandDrivenBackward(graph, k)  # kept across revisions on purpose
        next_id = (max(graph.arcs) + 1) if graph.arcs else 0
        counters["graphs"] += 1
        for revision in range(REVISIONS):
            snap_arcs, snap_terminals = snapshot(graph)
            snap_labels = {s: index.labels(s) for s in range(len(states))}
            revision_before = graph.revision
            started = perf_counter()
            if revision % 4 == 3:
                index.apply(Batch())
                counters["noop_batches"] += 1
                if graph.revision != revision_before:
                    record("noop_revision", seed, revision,
                           "no-op batch advanced the graph revision")
            elif revision % 3 == 2:
                batch = tiny_edit(rng, graph, allowed, next_id)
                next_id += 1
                index.apply(batch)
                counters["batches"] += 1
                index.apply(reversal_batch(graph, snap_arcs, snap_terminals))
                counters["reversal_batches"] += 1
                if {s: index.labels(s) for s in range(len(states))} != snap_labels:
                    record("reversal_labels", seed, revision, "labels differ after reversal")
            else:
                batch = tiny_edit(rng, graph, allowed, next_id)
                next_id += 1
                index.apply(batch)
                counters["batches"] += 1
            latencies.append((perf_counter() - started) * 1000)
            counters["revisions"] += 1

            fresh = Index(graph, k)
            model = ForwardModel(graph)
            for state in range(len(states)):
                counters["threshold_checks"] += 1
                if index.labels(state) != fresh.labels(state):
                    record("repair_vs_rebuild", seed, revision, state)
                counters["demand_checks"] += 1
                if demand.labels(state) != fresh.labels(state):
                    record("demand_vs_rebuild", seed, revision, state)
            counters["demand_cache_rows_max"] = max(counters["demand_cache_rows_max"],
                                                    len(demand.rows))
            spot = (revision * 7 + seed) % len(states)
            for state in (spot, (spot + 3) % len(states)):
                labels = index.labels(state)
                if not labels:
                    counters["witness_skipped_no_site"] += 1
                    continue
                for label in labels:
                    witness = index.witness(state, label.site)
                    replay = replay_arcs(graph, state, label.need_wh, witness["arc_ids"])
                    counters["witness_replays_executed"] += 1
                    if label.site not in graph.terminals[replay["terminal_state"]]:
                        record("witness_terminal", seed, revision, (state, label.site))
                    if label.need_wh > grid.reserve_wh and \
                            label.site in model.sites_at(label.need_wh - 1, state):
                        record("witness_minimality", seed, revision, (state, label.site))
    counters["apply_ms"] = {"p50": round(median(latencies), 3),
                            "p95": round(percentile(latencies, .95), 3),
                            "max": round(max(latencies), 3)}
    counters["mismatch_total"] = counters.get("mismatch_total", 0)
    return counters, mismatches


def part_b():
    from test_realism import fixture
    from dart_ev.realism.expansion import Footprint, compile_pair
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import OnlineFootprint, OnlineIndex
    from dart_ev.incremental.reference import full_direct

    counters = {"revisions": 0, "rebuild_checks": 0, "slow_checks": 0,
                "states_first": None, "states_max": 0, "states_last": None,
                "arcs_max": 0, "mismatch_total": 0}
    mismatches = []
    latencies = []
    caps = {"max_index_states": 2000, "max_index_arcs": 6000}
    top, cfg, ev, fit = fixture()
    footprint = OnlineFootprint(top)
    slow_footprint = Footprint(top)
    horizon, step = 18, 1
    build = lambda event, obs=(): Field(top, cfg, ev, fit, obs, "rush", 0, event)
    event_a = {"edges": ["a"], "on": 0, "off": 6, "speed": 1.5}
    event_b = {"edges": ["b"], "on": 0, "off": 18, "speed": 2.0}
    fallback = [["b", "d", 0, 7, 8], ["a", "b", 1, 5, 6]]
    cycle = [(build(event_a), "historical"), (build(None), "historical"),
             (build(event_b), "historical"), (build(None, fallback), "recent"),
             (build(None), "free"), (build(event_a), "historical"),
             (build(None), "historical"), (build(None, fallback), "recent")]
    active = OnlineIndex(footprint, cycle[0][0], ["a"], horizon, step, caps)
    known_ids = dict(active.ids)
    for revision in range(40):
        field, traffic = cycle[revision % len(cycle)]
        started = perf_counter()
        if revision:
            active.update(field, traffic=traffic)
        latencies.append((perf_counter() - started) * 1000)
        counters["revisions"] += 1
        graph = active.index.graph
        if any(active.ids[key] != value for key, value in known_ids.items()):
            mismatches.append({"kind": "id_stability", "revision": revision})
            counters["mismatch_total"] += 1
        known_ids.update(active.ids)
        counters["rebuild_checks"] += 1
        if label_rows(active.index) != label_rows(Index(graph, 2)):
            mismatches.append({"kind": "online_vs_rebuild", "revision": revision})
            counters["mismatch_total"] += 1
        states_now = len(graph.states)
        counters["states_first"] = states_now if counters["states_first"] is None \
            else counters["states_first"]
        counters["states_last"] = states_now
        counters["states_max"] = max(counters["states_max"], states_now)
        counters["arcs_max"] = max(counters["arcs_max"], len(graph.arcs))
        if revision % 5 == 4:
            counters["slow_checks"] += 1
            slow_graph, _ = compile_pair(slow_footprint.expand(
                field, ["a"], horizon, step, caps, traffic, prune=False))
            direct = full_direct(slow_graph)
            root_ids = {key: i for i, key in enumerate(slow_graph.states)}
            for key, ident in active.ids.items():
                expected = sorted(direct[root_ids[key]].values())[:2] \
                    if key in root_ids else []
                got = [row.need_wh for row in active.index.labels(ident)]
                if got != expected:
                    mismatches.append({"kind": "online_vs_direct", "revision": revision,
                                       "detail": str((key, got, expected))[:300]})
                    counters["mismatch_total"] += 1
    counters["update_ms"] = {"p50": round(median(latencies), 3),
                             "p95": round(percentile(latencies, .95), 3),
                             "max": round(max(latencies), 3)}
    return counters, mismatches


def main():
    counters_a, mismatches_a = part_a()
    counters_b, mismatches_b = part_b()
    receipt = {
        "kind": "step-4 correctness receipt (independent instances, revisions, "
                "threshold checks, executed witness replays, not-applicable "
                "counts, mismatches, seeds)",
        "seeds": {"abstract": [SEEDS.start, SEEDS.stop - 1], "online_fixture": "tests/test_realism.py fixture"},
        "abstract": counters_a,
        "online": counters_b,
        "adversarial_catalogue": "tests/test_exactness_adversarial.py (14 scenarios, pytest)",
        "retained_corpus": "results/source/comparator_verification.json (1,100 graphs / 2,200 batches)",
        "mismatches": (mismatches_a + mismatches_b)[:20],
        "mismatch_total": counters_a["mismatch_total"] + counters_b["mismatch_total"],
    }
    OUT.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"abstract": counters_a, "online": counters_b,
                      "mismatch_total": receipt["mismatch_total"]}, indent=1))
    if receipt["mismatch_total"]:
        print("MISMATCHES:", json.dumps(receipt["mismatches"][:3]))
        return 1
    print("exactness stress: zero unexplained mismatches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
