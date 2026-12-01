"""Reproducible exhaustive and seeded model checks against both references."""

from dataclasses import asdict
from itertools import product

from .energy import Inverse, reverse_steps
from .fixtures import tiny, tiny_edit
from .graph import Arc, Graph, Grid
from .index import Index
from .reference import forward_thresholds, full_direct, reachable_forward
from .schema import pack_index, digest


def require(condition, context):
    if not condition:
        raise AssertionError(context)


def validate_index(index, direct, independently=True):
    graph = index.graph
    count = 0
    for state, full in enumerate(direct):
        if independently:
            require(full == forward_thresholds(graph, state), ("forward disagreement", state, full))
        row = index.labels(state)
        expected = sorted(full.values())[:index.k]
        require([label.need_wh for label in row] == expected, ("order statistics", state, row, full))
        for label in row:
            require(label.need_wh == full[label.site], ("site threshold", state, label, full))
            index.witness(state, label.site)
            if independently and label.need_wh > graph.grid.reserve_wh:
                require(label.site not in reachable_forward(graph, state, label.need_wh - 1),
                        ("one-quantum check", state, label))
            count += 1
    return count


def label_rows(index):
    return [sorted((item.site, item.need_wh, item.arc_id) for item in row.values()) for row in index.rows]


def exhaustive():
    sequences = [samples for width in range(1, 5) for samples in product(range(-3, 4), repeat=width)]
    thresholds = 0
    for capacity in range(1, 5):
        for reserve in range(capacity + 1):
            for samples in sequences:
                inverse = Inverse.compile(samples, capacity, reserve)
                values = []
                for required in range(reserve, capacity + 1):
                    expected = None
                    for start in range(reserve, capacity + 1):
                        charge = start
                        for demand in samples:
                            charge -= demand
                            if charge < reserve:
                                break
                            charge = min(capacity, charge)
                        else:
                            if charge >= required:
                                expected = start
                                break
                    actual = inverse.requirement(required)
                    require(actual == expected == reverse_steps(samples, required, capacity, reserve),
                            (samples, capacity, reserve, required, expected, actual))
                    values.append(actual if actual is not None else capacity + 1)
                    thresholds += 1
                require(values == sorted(values) and inverse.requirement(None) is None, samples)
    cases = 0
    witnesses = 0
    pairs = [(0, 1), (0, 2), (1, 2)]
    for options in product((None, (-2,), (0,), (2,), (3, -3), (-3, 3)), repeat=3):
        arcs = [Arc(i, *pair, sequence) for i, (pair, sequence) in enumerate(zip(pairs, options))
                if sequence is not None]
        for sites in product(((), (0,), (1,), (0, 1)), repeat=3):
            terminals = [(x, s) for x, row in enumerate(sites) for s in row]
            graph = Graph(Grid(0, 2, 1, 3, 1), [("x", 0), ("x", 1), ("x", 2)], arcs, terminals)
            direct = full_direct(graph)
            for k in (1, 2):
                witnesses += validate_index(Index(graph, k), direct, independently=k == 1)
            cases += 1
    return {"inverse_comparisons": thresholds, "graphs": cases, "witnesses": witnesses}


def randomized(first=14000, count=1100, updates=2):
    witnesses = batches = 0
    for seed in range(first, first + count):
        rng, grid, states, arcs, terminals, allowed = tiny(seed)
        k = rng.randint(1, 8)
        main = Index(Graph(grid, states, arcs, terminals), k)
        full = Index(Graph(grid, states, arcs, terminals), k, all_sites=True)
        rebuilt = Index(Graph(grid, states, arcs, terminals), k)
        try:
            for step in range(updates + 1):
                if step:
                    batch = tiny_edit(rng, main.graph, allowed, len(arcs) + step)
                    main.apply(batch)
                    full.apply(batch)
                    rebuilt.apply(batch, rebuild=True)
                    batches += 1
                direct = full_direct(main.graph)
                require(label_rows(main) == label_rows(rebuilt), "repair/rebuild identities or witnesses")
                require([{s: label.need_wh for s, label in row.items()} for row in full.rows] == direct,
                        "incremental all-site labels")
                witnesses += validate_index(main, direct)
        except (ValueError, AssertionError) as error:
            raise AssertionError(f"Replay with randomized(first={seed}, count=1, updates={step})") from error
    return {"first_seed": first, "last_seed": first + count - 1, "graphs": count, "batches": batches,
            "witnesses": witnesses}


def run():
    return {"exhaustive": exhaustive(), "randomized": randomized()}
