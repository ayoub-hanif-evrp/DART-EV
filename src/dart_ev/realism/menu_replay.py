"""Physical route-menu comparator (review step 5).

Supersedes the historical keyed-path repricing in
``dart_ev.realism.decisive`` (``_capture_keyed_paths`` /
``_price_keyed_paths``), which stored time-expanded (arc id, source key,
target key) triples and discarded a menu path whenever a travel-time
revision landed the same physical movement on a different time layer.
That identity check is not a valid static-menu comparator: the physical
road sequence can remain perfectly legal while every timed identity
changes.

Representation: a menu path is the ordered physical movement sequence -
footprint move IDs plus the node sequence ``[start node, ..., site node]``
- together with the origin start node and the station ID (directed
approach and terminal position are the site node and the arrival layer
recomputed at replay).  Pricing replays the same physical sequence from
the original departure under the pricing field through
``CostView.row`` - the very movement machinery the graph builder uses -
so entry times, legal turn/connector delays, clock snapping, event
timing, recent-traffic cutoff and insertion delay are recomputed, never
rerouted.  A path is rejected only for an actual modeled cause:

- ``movement-unavailable``: the movement is not in the footprint template
  (modeled closure, illegal turn, station removed);
- ``deadline``: the movement exists but cannot be taken within the
  remaining clock at the replayed entry time;
- ``energy``: no starting charge in [reserve, capacity] traverses the
  replayed signed samples without breaching the reserve;
- ``terminal-mismatch`` / ``origin-mismatch``: representation guards.

Thresholds are the exact fixed-sequence inverse fold (``reverse_steps``)
over the replayed samples, in internal solver ticks; Wh conversion
happens only at export through ``dart_ev.incremental.units``.  Menus are
secondary approximations: the exact index / demand-driven comparators
remain primary, and exact-solver witnesses are never menu candidates.
"""

from heapq import heappop, heappush

from dart_ev.incremental.energy import reverse_steps

REASONS = ("movement-unavailable", "deadline", "energy",
           "terminal-mismatch", "origin-mismatch")


def grid_layers(graph):
    grid = graph.grid
    return (grid.deadline_s - grid.start_s) // grid.step_s


def capture_path(graph, source, arc_ids):
    """Physical representation of one expanded-graph witness path."""
    layers = grid_layers(graph)
    nodes = [graph.states[source][0]]
    moves = []
    state = source
    for arc_id in arc_ids:
        movement = graph.outgoing[state].get(arc_id)
        if movement is None:
            raise ValueError("witness arc does not leave the current state")
        moves.append(arc_id // (layers + 1))
        state = movement.arc.target
        nodes.append(graph.states[state][0])
    return {"nodes": nodes, "moves": moves}


def capture_menu(graph, source, menu):
    """Capture {site: [arc-id paths]} as physical movement sequences."""
    captured = {}
    for site, paths in menu.items():
        converted = []
        for arc_ids in paths:
            path = capture_path(graph, source, arc_ids) | {"site": site}
            if path["nodes"][-1] != f"site:{site}":
                raise ValueError("menu path does not terminate at its site")
            converted.append(path)
        captured[site] = converted
    return captured


def sequence_threshold(samples_sequence, capacity, reserve):
    """Exact minimum starting charge (ticks) for one fixed sample sequence."""
    need = reserve
    for samples in reversed(samples_sequence):
        need = reverse_steps(samples, need, capacity, reserve)
        if need is None:
            return None
    return need


def _infeasible(reason, step):
    return {"status": "infeasible", "reason": reason, "step": step,
            "threshold_ticks": None, "arrival_layer": None}


def replay_path(view, origin_key, path):
    """Replay one physical sequence under a CostView's field.

    ``view`` is a ``dart_ev.realism.online.CostView`` bound to the pricing
    field, step, budget and traffic model.  Returns feasibility, the exact
    threshold in ticks, and the recomputed arrival layer.
    """
    field = view.field
    capacity = round(field.vehicle["capacity_wh"] * field.units)
    reserve = int(field.config["reserve_wh"] * field.units)
    nodes = path["nodes"]
    if origin_key[0] != nodes[0]:
        return _infeasible("origin-mismatch", 0)
    current, samples_sequence = origin_key, []
    for step, nxt in enumerate(nodes[1:], 1):
        offered = None
        for arc_id, (target, samples) in view.row(current).items():
            if target[0] == nxt:
                offered = (target, samples)
                break
        if offered is None:
            edge = current[0].removeprefix("start:")
            template = {child for child, *_ in view.moves[edge]}
            reason = "deadline" if nxt in template else "movement-unavailable"
            return _infeasible(reason, step)
        current, samples = offered
        samples_sequence.append(samples)
    if current[0] != f"site:{path['site']}":
        return _infeasible("terminal-mismatch", len(nodes) - 1)
    if current[1] > view.layers:
        return _infeasible("deadline", len(nodes) - 1)
    need = sequence_threshold(samples_sequence, capacity, reserve)
    if need is None:
        return _infeasible("energy", len(nodes) - 1)
    return {"status": "feasible", "reason": None, "step": None,
            "threshold_ticks": need, "arrival_layer": current[1],
            "steps": len(samples_sequence)}


def price_menu(view, origin_key, menu):
    """Best feasible threshold per site plus every per-path replay."""
    priced, replays = {}, []
    for site, paths in menu.items():
        for path in paths:
            result = replay_path(view, origin_key, path)
            replays.append({"site": site, "nodes": path["nodes"], **result})
            if result["status"] == "feasible" and (
                    site not in priced or result["threshold_ticks"] < priced[site]):
                priced[site] = result["threshold_ticks"]
    return priced, replays


def _earliest_path(graph, source, site, banned_moves, layers):
    """Earliest-arrival arc path to a site, skipping banned physical moves."""
    dist = {source: graph.states[source][1]}
    prev, heap = {}, [(dist[source], source)]
    while heap:
        layer, state = heappop(heap)
        if layer != dist.get(state):
            continue
        if site in graph.terminals[state]:
            arc_ids = []
            while state != source:
                state, arc_id = prev[state]
                arc_ids.append(arc_id)
            return arc_ids[::-1]
        for arc_id, movement in sorted(graph.outgoing[state].items()):
            if arc_id // (layers + 1) in banned_moves:
                continue
            target = movement.arc.target
            target_layer = graph.states[target][1]
            if target_layer < dist.get(target, 1 << 62):
                dist[target] = target_layer
                prev[target] = (state, arc_id)
                heappush(heap, (target_layer, target))
    return None


def generate_menu(graph, source, sites, limit):
    """Up to ``limit`` physically diverse earliest paths per site.

    Diversity is by physical movement (successive earliest paths ban the
    physical moves already used), not by timed arc identity; identical
    node sequences are deduplicated deterministically.  Sites with no
    path are absent - an empty menu entry is not evidence that the
    network has no feasible route.
    """
    layers = grid_layers(graph)
    menu = {}
    for site in sites:
        banned, paths, seen = set(), [], set()
        for _ in range(limit):
            arc_ids = _earliest_path(graph, source, site, banned, layers)
            if arc_ids is None:
                break
            path = capture_path(graph, source, arc_ids) | {"site": site}
            banned |= set(path["moves"])
            key = tuple(path["nodes"])
            if key in seen:
                continue
            seen.add(key)
            paths.append(path)
        if paths:
            menu[site] = paths
    return menu
