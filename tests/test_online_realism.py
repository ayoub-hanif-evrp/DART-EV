from dataclasses import asdict
import random

import pytest

from dart_ev.incremental import Batch, Index
from dart_ev.incremental.reference import full_direct
from dart_ev.incremental.verification import label_rows
from dart_ev.realism.expansion import Footprint, IndexLimit, compile_pair
from dart_ev.realism.models import Field
from dart_ev.realism.online import OnlineFootprint, OnlineIndex
from test_realism import fixture


CAPS = {"max_index_states":2000,"max_index_arcs":6000}


def topology_rows(index):
    graph = index.graph
    return {arc.arc.id: (graph.states[arc.arc.source],graph.states[arc.arc.target],arc.arc.samples)
            for arc in graph.arcs.values()}


def compare(online, slow, root, k):
    current = online.index
    assert label_rows(current) == label_rows(Index(current.graph,k))
    direct = full_direct(slow.graph)
    for key,ident in online.ids.items():
        slow_id = root.get(key)
        known = direct[slow_id] if slow_id is not None else {}
        expected = sorted(known.values())[:k]
        labels = current.labels(ident)
        assert [row.need_wh for row in labels] == expected
        assert all(row.need_wh == known[row.site] for row in labels)
        for row in labels:
            assert current.witness(ident,row.site)["minimum_wh_at_threshold"] >= current.graph.grid.reserve_wh
    # Every online arc agrees with the independent loose-bound expansion.
    old_rows = topology_rows(slow)
    assert all(old_rows[i] == arc for i,arc in topology_rows(current).items())


@pytest.mark.parametrize("seed",range(16))
def test_online_migration_and_local_reopen(seed):
    top,cfg,ev,fit = fixture()
    rng = random.Random(seed)
    cfg = cfg | {"reserve_wh":rng.randrange(4)}
    fit["motion"]["insertion_s"]["rush"] = .5
    footprint,old = OnlineFootprint(top),Footprint(top)
    step = rng.choice((1,2))
    horizon = 18
    build = lambda event,obs=(): Field(top,cfg,ev,fit,obs,"rush",0,event)
    event = {"edges":["a"],"on":0,"off":rng.randint(2,6),"speed":rng.uniform(1,5)}
    fallback = [["b","d",0,7,8],["a","b",1,5,6]]
    initial = build(event)
    active = OnlineIndex(footprint,initial,["a"],horizon,step,CAPS)
    samples = [(initial,"historical"),(build(None),"historical"),
               (build(event | {"edges":["b"],"off":horizon}),"historical"),
               (build(None,fallback),"recent"),(build(None),"free"),(build(event),"historical")]
    for i,(field,method) in enumerate(samples):
        if i:
            before = dict(active.ids)
            active.update(field,traffic=method)
            assert all(active.ids[key]==value for key,value in before.items())
        graph,_ = compile_pair(old.expand(field,["a"],horizon,step,CAPS,method,prune=False))
        slow = Index(graph,2)
        compare(active,slow,{key:id_ for id_,key in enumerate(graph.states)},2)


def test_failed_migration_preserves_live_index():
    top,cfg,ev,fit = fixture()
    make = lambda event: Field(top,cfg,ev,fit,[],"rush",0,event)
    footprint = OnlineFootprint(top)
    imposed = make({"edges":["a"],"on":0,"off":16,"speed":.01})
    route = OnlineIndex(footprint,imposed,["a"],16,1,CAPS)
    original = route.index.graph.states,label_rows(route.index)
    route.limits = {"max_index_states":len(original[0]),"max_index_arcs":1000}
    with pytest.raises(IndexLimit):
        route.update(make(None))
    assert (route.index.graph.states,label_rows(route.index)) == original
    assert route.view.field is imposed
    assert not asdict(route.index.apply(Batch()))["changed_arcs"]
