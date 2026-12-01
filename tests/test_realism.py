"""Checks for causal forecasts and the exact sparse time-graph representation."""

from itertools import product

from dart_ev.incremental import Index
from dart_ev.incremental.forward_oracle import reachable_forward
from dart_ev.incremental.verification import label_rows
from dart_ev.realism.computational import on_demand
from dart_ev.realism.expansion import Footprint, compile_pair, patch_between
from dart_ev.realism.models import Field, collect, signed_work, snap


def fixture():
    topology = {
        "roads":{"a":[12,12,[[0,0],[12,0]],1], "b":[12,12,[[12,0],[24,0]],1],
                 "c":[18,12,[[12,0],[30,0]],1],"d":[12,12,[[24,0],[36,0]],1]},
        "turns":{"a":{"b":[1,.1,[]],"c":[1,.1,[]]},"b":{"a":[0,0,[]],"d":[0,0,[]]},
                 "c":{"d":[0,0,[]]}}, "origins":["a"],
        "stations":[{"edge":"b","arrival_pos_m":6},{"edge":"d","arrival_pos_m":12}],
    }
    config = {"lag_s":2,"bin_s":2,"recent_window_s":8,"recent_horizon_s":2,"minimum_support":1,
              "prior_strength":1,"energy_ticks_per_wh":1,"reserve_wh":2,"distance_wh_per_m":.14}
    vehicle = {"capacity_wh":12,"mass_kg":1500,"rotating_mass_kg":32,"drag_coefficient":.3,
               "resistance_area_m2":2,"rolling_coefficient":.01,"propulsion_efficiency":.9,
               "recuperation_efficiency":.7,"auxiliary_w":800}
    shape = {"boundary_mps":dict.fromkeys(topology["roads"],6.),"dwell_fraction":{},"insertion_s":{}}
    fit = {"traffic":{"rush":{}},"motion":shape}
    return topology,config,vehicle,fit


def test_support_cutoff_and_connector_floor():
    rows = [["a","b",1,3,4],["a","c",0,1,9],["a","c",3,4,5],["a","b",5,6,7]]
    here = collect(rows, 2, cutoff=5, window=4)
    assert here["a","b",-1] == [1,2,1]
    assert here["a","c",-1] == [1,1,1]
    assert sum(r[0] for key,r in here.items() if key[2] == -1 and key[1]) == 2
    topology,cfg,ev,fit = fixture()
    field=Field(topology,cfg,ev,fit,rows,"rush",7)
    assert field.cutoff == 5
    assert field.travel("a","b",7,"free").internal >= .1
    assert field.travel("b",None,7,"recent").internal == 0


def test_timing_no_waiting_and_non_fifo():
    topology,cfg,ev,fit=fixture()
    event={"edges":["a"],"on":0,"off":2,"speed":1}
    view=Field(topology,cfg,ev,fit,[],"rush",0,event)
    assert view.travel("a","b",0,"historical").road > 2+view.travel("a","b",2,"historical").road
    assert [snap(x,1) for x in (0.,.001,1.,1.00001)] == [1,1,1,2]
    assert snap(.001,0) == .001
    path=view.path(["a","b"],6,1,"recent","motion",5,details=True)
    assert path["path_trace"][0][2] == 0
    assert path["elapsed_s"] == sum(sum(row[3:7]) for row in path["path_trace"])


def test_signed_work_profile_keeps_braking_and_stopped_aux():
    _,_,ev,_=fixture()
    work=signed_work(0,10,0,0,12,0,ev)
    assert round(sum(work),4) == round(800*10/3600,4)
    regen=signed_work(5,1,8,2,12,0,ev)
    assert min(regen) < 0


def test_sparse_and_union_reference_coverage():
    topology,cfg,ev,fit=fixture()
    footprint=Footprint(topology)
    events=[None,{"edges":["a"],"on":0,"off":2,"speed":1}]
    caps={"max_index_states":1000,"max_index_arcs":3000}
    comparisons = 0
    for step, budget in product((1,2), (8,12,16)):
        views=[Field(topology,cfg,ev,fit,[],"rush",0,event) for event in events]
        a,b=(footprint.expand(view,["a"],budget,step,caps) for view in views)
        graph,roots,old,sites1,new,sites2=compile_pair(a,b)
        idx=Index(graph,2)
        for view, expected in zip(views,(a,b)):
            reachable = footprint.expand(view,["a"],budget,step,caps,prune=False)
            full, full_roots=compile_pair(reachable)
            reference=Index(full,2)
            if expected is b:
                idx.apply(patch_between(old,sites1,new,sites2))
            assert [x.need_wh for x in reference.labels(full_roots["a"])] == [x.need_wh for x in idx.labels(roots["a"])]
            oracle, _ = on_demand(graph,roots["a"],2)
            assert sorted(value for value,_ in oracle) == [x.need_wh for x in idx.labels(roots["a"])]
            assert label_rows(idx) == label_rows(Index(graph,2))
            for source, terminals in enumerate(graph.terminals):
                if terminals:
                    assert reachable_forward(graph,source,1) == set()
                    assert reachable_forward(graph,source,2) >= terminals
            comparisons += 1
    assert comparisons == 12


def test_independent_forward_enumeration_of_physical_paths():
    """Enumerate every battery and physical path without sparse-state pruning."""
    topology,cfg,ev,fit=fixture()
    footprint=Footprint(topology)
    caps={"max_index_states":1000,"max_index_arcs":3000}
    for step, budget, closes, reserve in product((1,2),(4,6,8),(1,2,4),(0,2,4)):
        config=cfg | {"reserve_wh":reserve}
        view=Field(topology,config,ev,fit,[],"rush",0,{"edges":["a"],"on":0,"off":closes,"speed":3})
        index_graph,origin=compile_pair(footprint.expand(view,["a"],budget,step,caps))
        index=Index(index_graph,2)
        thresholds={}
        terminal={row["edge"]:(i,row["arrival_pos_m"]) for i,row in enumerate(topology["stations"])}
        for battery in range(reserve,13):
            pending=[("a",0,battery,True)]
            while pending:
                node, departure, charge, first=pending.pop()
                successors=[(child,None,None) for child in topology["turns"].get(node,{})]
                if node in terminal:
                    site,end=terminal[node]
                    successors.append((None,end,site))
                for child, end, site in successors:
                    road,via,wait,samples,_=view.movement(node,child,departure,"recent","motion",end,first)
                    from math import ceil
                    arrive=departure+max(step,step*ceil((road+via+wait)/step))
                    if arrive>budget:
                        continue
                    next_charge=charge
                    for amount in samples:
                        if next_charge-amount<reserve:
                            break
                        next_charge=min(12,next_charge-amount)
                    else:
                        if site is None:
                            pending.append((child,arrive,next_charge,False))
                        else:
                            thresholds.setdefault(site,battery)
        thresholds_index={row.site:row.need_wh for row in index.labels(origin["a"])}
        assert thresholds==thresholds_index
