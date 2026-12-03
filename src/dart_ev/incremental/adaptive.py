"""Work-budgeted exact repair with a full-rebuild fallback.

This module is deliberately separate from :mod:`dart_ev.incremental.index`:
the sealed release protocol hashes the frozen solver files, so new repair
policies must compose the existing ``Index`` API instead of editing it.
"""

from heapq import heapify, heappop, heappush

from .index import RepairStats


def apply_adaptive(index, batch, work_budget, *, diagnostics=True):
    """Repair ``index`` under a recomputed-state budget, else rebuild.

    Runs the usual reverse-time repair while counting recomputed states.
    If that count exceeds ``work_budget``, the partially repaired rows are
    discarded and every row is rebuilt in decreasing time order on the
    already-mutated graph.  The graph is mutated exactly once, and the
    rebuild overwrites all rows, so no stale or partially repaired label
    can escape.  Empty edits return immediately with mode ``"noop"``.

    Returns ``(RepairStats, info)`` where info records the branch taken
    and any wasted repair work.
    """
    index._check_revision()
    graph = index.graph
    dirty, arcs, terminals = graph.apply(batch)
    index._revision = graph.revision
    if not dirty:
        return RepairStats(0, 0, 0, 0, 0, 0), {"mode": "noop", "wasted_recomputed": 0}
    ranks = graph.rank
    queue = [ranks[state] for state in dirty]
    heapify(queue)
    recomputed = changed = touches = 0
    max_queue = len(queue)
    while queue:
        if recomputed > work_budget:
            index._rebuild()
            return (
                RepairStats(arcs, terminals, len(graph.states), 0, touches, max_queue),
                {"mode": "rebuild_after_repair", "wasted_recomputed": recomputed},
            )
        state = graph.order[heappop(queue)]
        row = index._row(state)
        previous = index.rows[state]
        index.rows[state] = row
        recomputed += 1
        if row != previous:
            changed += 1
            sources = graph.predecessors[state]
            touches += len(sources)
            for predecessor in sources:
                if predecessor not in dirty:
                    dirty.add(predecessor)
                    heappush(queue, ranks[predecessor])
            max_queue = max(max_queue, len(queue))
    return (
        RepairStats(arcs, terminals, recomputed, changed, touches, max_queue),
        {"mode": "repair", "wasted_recomputed": 0},
    )
