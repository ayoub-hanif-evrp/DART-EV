"""Verify the new exact comparators on the retained 1,100-graph corpus.

Mirrors dart_ev.incremental.verification.randomized (seeds 14000-15099,
two mixed batches per graph = 2,200 batches) and additionally checks, at
every revision and every state:

- ForwardModel rank thresholds against the all-site direct reference,
  including per-site minimality and internally replayed witnesses;
- ForwardModel known-charge counts against the direct reference;
- DemandDrivenBackward labels (one instance kept across batches, so its
  revision cache invalidation is exercised);
- priced 3-path menus never undercut the exact per-site threshold.

Writes results/source/comparator_verification.json. Exit code is nonzero
if any unexplained mismatch is found.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dart_ev.incremental.fixtures import tiny, tiny_edit
from dart_ev.incremental.forward_search import (
    DemandDrivenBackward, ForwardModel, menu_site_paths, menu_thresholds)
from dart_ev.incremental.graph import Graph
from dart_ev.incremental.index import Index
from dart_ev.incremental.reference import full_direct

OUT = Path(__file__).resolve().parents[1] / "results/source/comparator_verification.json"


def main():
    counters = {"graphs": 0, "batches": 0, "revisions": 0, "states": 0,
                "rank_checks": 0, "known_checks": 0, "demand_checks": 0, "menu_checks": 0}
    mismatches = []

    def record(kind, seed, step, state, detail):
        if len(mismatches) < 20:
            mismatches.append({"kind": kind, "seed": seed, "step": step,
                               "state": state, "detail": str(detail)[:300]})
        counters["mismatch_total"] = counters.get("mismatch_total", 0) + 1

    for seed in range(14000, 14000 + 1100):
        rng, grid, states, arcs, terminals, allowed = tiny(seed)
        k = rng.randint(1, 8)
        graph = Graph(grid, states, arcs, terminals)
        index = Index(graph, k)
        demand = DemandDrivenBackward(graph, k)  # kept across batches on purpose
        site_ids = sorted({s for _, s in terminals})
        counters["graphs"] += 1
        for step in range(3):
            if step:
                batch = tiny_edit(rng, graph, allowed, len(arcs) + step)
                index.apply(batch)
                counters["batches"] += 1
            counters["revisions"] += 1
            direct = full_direct(graph)
            model = ForwardModel(graph)
            capacity, reserve = grid.capacity_wh, grid.reserve_wh
            for state in range(len(states)):
                counters["states"] += 1
                expected = direct[state]
                prefix = sorted(expected.values())[:k]

                ranked = model.rank_thresholds(state, k)
                counters["rank_checks"] += 1
                if [r["threshold_wh"] for r in ranked] != prefix:
                    record("rank_values", seed, step, state,
                           ([r["threshold_wh"] for r in ranked], prefix))
                for row in ranked:
                    if expected.get(row["site"]) != row["threshold_wh"]:
                        record("rank_site", seed, step, state, row)

                labels = demand.labels(state)
                counters["demand_checks"] += 1
                if [label.need_wh for label in labels] != prefix:
                    record("demand_values", seed, step, state,
                           ([label.need_wh for label in labels], prefix))
                for label in labels:
                    if expected.get(label.site) != label.need_wh:
                        record("demand_site", seed, step, state, label)

                batteries = {reserve, capacity}
                for value in expected.values():
                    batteries |= {value - 1, value, value + 1}
                for battery in sorted(b for b in batteries if reserve <= b <= capacity):
                    reply = model.known_charge(state, battery, k, witnesses=False)
                    counters["known_checks"] += 1
                    reachable = sum(1 for v in expected.values() if v <= battery)
                    if reply["n_reachable_capped"] != min(reachable, k):
                        record("known_count", seed, step, state,
                               (battery, reply["n_reachable_capped"], reachable))
                    if (reply["status"] == "ok") != (reachable >= k):
                        record("known_status", seed, step, state, (battery, reply["status"]))
                    for site in reply["reachable_sites"]:
                        if expected.get(site, capacity + 1) > battery:
                            record("known_site", seed, step, state, (battery, site))

                menu = menu_site_paths(graph, state, site_ids, paths_per_site=3)
                priced = menu_thresholds(graph, state, menu)
                counters["menu_checks"] += 1
                for site, value in priced.items():
                    if site not in expected or value < expected[site]:
                        record("menu_undercut", seed, step, state, (site, value))

    receipt = {"corpus": "verification.randomized seeds 14000-15099, updates=2",
               "counters": counters, "mismatches": mismatches,
               "mismatch_total": counters.get("mismatch_total", 0)}
    OUT.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    print(json.dumps(receipt["counters"]))
    if receipt["mismatch_total"]:
        print("MISMATCHES:", json.dumps(mismatches[:3]))
        return 1
    print("comparator verification: zero unexplained mismatches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
