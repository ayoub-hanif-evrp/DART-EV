"""Physical route-menu regression fixtures (review step 5).

The historical keyed repricing discarded a menu path whenever a travel
time revision moved the same physical movement to a different time
layer.  These fixtures prove the physical-sequence replay prices such
paths, rejects only genuine modeled causes (closure, deadline, energy,
station removal), and agrees with the equivalent expanded-graph witness
pricing on the same grid.
"""

import copy

import pytest

from dart_ev.incremental.forward_search import path_threshold
from dart_ev.realism.menu_replay import (
    capture_menu, generate_menu, price_menu, replay_path, sequence_threshold)
from dart_ev.realism.models import Field
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineIndex
from test_realism import fixture

CAPS = {"max_index_states": 2000, "max_index_arcs": 6000}
HORIZON, STEP = 18, 1
ORIGIN_KEY = ("start:a", 0)


def make(top, cfg, ev, fit, event=None):
    return Field(top, cfg, ev, fit, [], "rush", 0, event)


def setup_active(event=None):
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)  # the stock 12 Wh fixture reaches no site
    footprint = OnlineFootprint(top)
    field = make(top, cfg, ev, fit, event)
    active = OnlineIndex(footprint, field, ["a"], HORIZON, STEP, CAPS)
    return top, cfg, ev, fit, footprint, field, active


def view_for(footprint, field):
    return CostView(footprint, field, STEP, HORIZON, "historical")


def walk_threshold(graph, source, nodes):
    """Price a node sequence on an expanded graph (independent matched check)."""
    state, arc_ids = source, []
    for nxt in nodes[1:]:
        for arc_id, movement in sorted(graph.outgoing[state].items()):
            if graph.states[movement.arc.target][0] == nxt:
                arc_ids.append(arc_id)
                state = movement.arc.target
                break
        else:
            return None
    need, _ = path_threshold(graph, source, arc_ids)
    return need


def test_capture_and_same_grid_matched_pricing():
    *_, footprint, field, active = setup_active()
    graph, source = active.index.graph, active.sources["a"]
    sites = sorted({s for terms in graph.terminals for s in terms})
    assert sites == [0, 1]
    menu = generate_menu(graph, source, sites, 2)
    assert set(menu) == {0, 1}
    priced, replays = price_menu(view_for(footprint, field), ORIGIN_KEY, menu)
    exact = {row.site: row.need_wh for row in active.index.labels(source)}
    for replay in replays:
        assert replay["status"] == "feasible"
        # Same-grid matched check: replay equals expanded-witness pricing.
        assert replay["threshold_ticks"] == walk_threshold(graph, source, replay["nodes"])
    for site, value in priced.items():
        assert value >= exact[site]  # a menu never undercuts the exact threshold


def test_travel_time_change_rewires_but_route_stays_legal():
    top, cfg, ev, fit, footprint, field0, active = setup_active()
    graph0, source = active.index.graph, active.sources["a"]
    sites = sorted({s for terms in graph0.terminals for s in terms})
    menu = generate_menu(graph0, source, sites, 2)
    states0 = graph0.states
    # Historical keyed identities of every captured path.
    keyed = {}
    for site, paths in menu.items():
        keyed[site] = []
        for path in paths:
            chain, state = [], source
            for nxt in path["nodes"][1:]:
                for arc_id, movement in sorted(graph0.outgoing[state].items()):
                    if states0[movement.arc.target][0] == nxt:
                        chain.append((arc_id, states0[state], states0[movement.arc.target]))
                        state = movement.arc.target
                        break
            keyed[site].append(chain)
    # Slow road "a" down: the same physical routes land on later layers.
    field1 = make(top, cfg, ev, fit, {"edges": ["a"], "on": 0, "off": HORIZON, "speed": 2.0})
    active.update(field1, traffic="historical")
    graph1 = active.index.graph
    discarded = 0
    for chains in keyed.values():
        for chain in chains:
            alive = True
            for arc_id, source_key, target_key in chain:
                state = active.ids.get(source_key)
                movement = graph1.outgoing[state].get(arc_id) if state is not None else None
                if movement is None or graph1.states[movement.arc.target] != target_key:
                    alive = False
                    break
            discarded += 0 if alive else 1
    assert discarded >= 1  # the old rule throws legal routes away here
    priced, replays = price_menu(view_for(footprint, field1), ORIGIN_KEY, menu)
    assert priced  # ... while physical replay still prices the menu
    for replay in replays:
        assert replay["status"] == "feasible", replay
        assert replay["threshold_ticks"] == walk_threshold(graph1, source, replay["nodes"])
    exact = {row.site: row.need_wh for row in active.index.labels(source)}
    for site, value in priced.items():
        assert value >= exact[site]


def test_true_closure_is_movement_unavailable():
    top, cfg, ev, fit, footprint, field, active = setup_active()
    graph, source = active.index.graph, active.sources["a"]
    menu = generate_menu(graph, source, [1], 3)
    path = menu[1][0]
    assert path["nodes"] == ["start:a", "b", "d", "site:1"]
    closed = copy.deepcopy(top)
    closed["turns"]["b"] = {"a": closed["turns"]["b"]["a"]}  # b->d removed
    footprint2 = OnlineFootprint(closed)
    view2 = view_for(footprint2, make(closed, cfg, ev, fit))
    result = replay_path(view2, ORIGIN_KEY, path)
    assert result["status"] == "infeasible" and result["reason"] == "movement-unavailable"
    assert result["step"] == 2  # fails exactly at the removed b->d movement


def test_deadline_crossing_is_rejected_as_deadline():
    top, cfg, ev, fit, footprint, field, active = setup_active()
    graph, source = active.index.graph, active.sources["a"]
    menu = generate_menu(graph, source, [0], 1)
    slow = make(top, cfg, ev, fit, {"edges": ["a"], "on": 0, "off": HORIZON, "speed": 0.5})
    result = replay_path(view_for(footprint, slow), ORIGIN_KEY, menu[0][0])
    assert result["status"] == "infeasible" and result["reason"] == "deadline"


def test_station_unavailability():
    top, cfg, ev, fit, footprint, field, active = setup_active()
    graph, source = active.index.graph, active.sources["a"]
    menu = generate_menu(graph, source, [0], 1)
    reduced = copy.deepcopy(top)
    reduced["stations"] = [row for row in reduced["stations"] if row["edge"] != "b"]
    footprint2 = OnlineFootprint(reduced)
    view2 = view_for(footprint2, make(reduced, cfg, ev, fit))
    result = replay_path(view2, ORIGIN_KEY, menu[0][0])
    assert result["status"] == "infeasible" and result["reason"] == "movement-unavailable"


def test_menu_limits_diversity_and_no_undercut():
    *_, footprint, field, active = setup_active()
    graph, source = active.index.graph, active.sources["a"]
    exact = {row.site: row.need_wh for row in active.index.labels(source)}
    sizes = {}
    for limit in (2, 3, 5, 10):
        menu = generate_menu(graph, source, [0, 1], limit)
        sizes[limit] = {site: len(paths) for site, paths in menu.items()}
        for paths in menu.values():
            assert len({tuple(p["nodes"]) for p in paths}) == len(paths)
        priced, replays = price_menu(view_for(footprint, field), ORIGIN_KEY, menu)
        for site, value in priced.items():
            best = min(r["threshold_ticks"] for r in replays
                       if r["site"] == site and r["status"] == "feasible")
            assert value == best and value >= exact[site]
    assert sizes[2][1] <= sizes[3][1] <= sizes[5][1] <= sizes[10][1] <= 10


def test_no_witness_empty_menu_is_not_an_error():
    top, cfg, ev, fit = fixture()
    isolated = copy.deepcopy(top)
    isolated["turns"] = {"a": {"b": isolated["turns"]["a"]["b"]},
                         "b": {"a": isolated["turns"]["b"]["a"]}, "c": {}}
    footprint = OnlineFootprint(isolated)
    active = OnlineIndex(footprint, make(isolated, cfg, ev, fit),
                         ["a"], HORIZON, STEP, CAPS)
    graph, source = active.index.graph, active.sources["a"]
    assert generate_menu(graph, source, [1], 3) == {}
    priced, replays = price_menu(view_for(footprint, make(isolated, cfg, ev, fit)),
                                 ORIGIN_KEY, {})
    assert priced == {} and replays == []


def test_sequence_threshold_saturation_and_ties():
    # Saturation: charge clips at capacity between the two consumptions.
    assert sequence_threshold([(8, -50), (8,)], 10, 2) == 10
    assert sequence_threshold([(5,)], 10, 2) == 7
    assert sequence_threshold([(-5,)], 10, 2) == 2  # reserve floor
    assert sequence_threshold([(11,)], 10, 2) is None  # energy-infeasible
    # Ties: one (6,) movement and two (3,) movements both need exactly 8.
    assert sequence_threshold([(6,)], 20, 2) == sequence_threshold([(3,), (3,)], 20, 2) == 8


def test_terminal_mismatch_and_capture_guard():
    top, cfg, ev, fit, footprint, field, active = setup_active()
    graph, source = active.index.graph, active.sources["a"]
    menu = generate_menu(graph, source, [0], 1)
    forged = dict(menu[0][0])
    forged["site"] = 1  # the physical sequence ends at site:0, not site:1
    result = replay_path(view_for(footprint, field), ORIGIN_KEY, forged)
    assert result["status"] == "infeasible" and result["reason"] == "terminal-mismatch"
    witness = active.index.witness(source, 0)
    with pytest.raises(ValueError):
        capture_menu(graph, source, {1: [witness["arc_ids"]]})
