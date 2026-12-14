"""Causal reachable-state updates for the exact fixed-deadline index."""

from collections import defaultdict
from dataclasses import asdict
from heapq import heappop, heappush
import math
from time import perf_counter_ns

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.graph import _Movement
from .expansion import Footprint, IndexLimit, queries
from .models import snap


def millis(start):
    return (perf_counter_ns()-start)/1e6


class OnlineGraph(Graph):
    """Keep existing IDs when new reachable states enter the graph."""

    def __init__(self, *args):
        self._samples = {}
        super().__init__(*args)

    def _compile(self, arc):
        known = self._samples.get(id(arc.samples))
        if known is None:
            data = super()._compile(arc)
            self._samples[id(arc.samples)] = arc.samples, data.inverse
            return data
        source, target = self.state(arc.source), self.state(arc.target)
        if self.states[source][1] >= self.states[target][1]:
            raise ValueError("each arc must strictly advance time")
        return _Movement(arc, known[1])

    def apply(self, batch):
        start = perf_counter_ns()
        result = super().apply(batch)
        self.mutation_ms = millis(start)
        return result

    def append_isolates(self, keys):
        """An isolated nonterminal has an empty threshold row in every index.

        Bumps ``revision`` whenever states are registered so semantic digests
        and memoized snapshot identities cannot silently reuse a stale graph.
        """
        if not keys:
            return
        count = len(keys)
        self.states += tuple(keys)
        self.outgoing.extend({} for _ in keys)
        self.predecessors.extend({} for _ in keys)
        self.terminals.extend(set() for _ in keys)
        self.order = tuple(sorted(range(len(self.states)), key=lambda state:(self.states[state][1],state), reverse=True))
        self.rank.extend([0]*count)
        for rank,state in enumerate(self.order):
            self.rank[state] = rank
        self.revision += 1
        if hasattr(self, "_semantic_digest_memo"):
            try:
                delattr(self, "_semantic_digest_memo")
            except Exception:
                self._semantic_digest_memo = None


class OnlineFootprint(Footprint):
    def __init__(self, topology):
        super().__init__(topology)
        self._static = {}

    def grid_geometry(self, step):
        """Admissible layer distances include the connector floor and rounding."""
        if step not in self._static:
            reverse, queue, lower = defaultdict(list), [], {}
            minimum_moves = {}
            for node in self.moves:
                length,speed,*_ = self.topology["roads"][node]
                moves = []
                for child,end,offset in self.moves[node]:
                    if end is None:
                        via = self.topology["turns"][node][child][1]
                        optimistic = snap(length/speed+via-1e-8,step)//step
                        reverse[child].append((node,optimistic))
                    else:
                        optimistic = snap(end/speed-1e-8,step)//step
                        lower[node] = optimistic
                        heappush(queue,(optimistic,node))
                    moves.append((child,end,offset,optimistic))
                minimum_moves[node] = moves
            while queue:
                value,child = heappop(queue)
                if value == lower[child]:
                    for parent,duration in reverse[child]:
                        option = value+duration
                        if option < lower.get(parent,math.inf):
                            lower[parent] = option
                            heappush(queue,(option,parent))
            self._static[step] = (minimum_moves,lower)
        return self._static[step]


class CostView:
    """Movement templates scoped to one immutable field, request grid and model."""

    def __init__(self, footprint, field, step, budget, traffic):
        self.footprint, self.field, self.traffic = footprint,field,traffic
        self.step, self.layers = step,budget//step
        self.moves, self.lower = footprint.grid_geometry(step)
        self.cache = {}
        self.hits = self.misses = 0
        self.event_edges = set(field.event["edges"]) if field.event else set()
        self.period = field.config["bin_s"]
        self.recent_until = field.issue+field.config["recent_horizon_s"]
        self.insertion = field.motion["insertion_s"].get(field.condition,0.)

    def dependencies(self, previous):
        a,b = self.field,previous.field
        if (self.traffic != previous.traffic or a.issue != b.issue or
            a.condition != b.condition or a.config != b.config or a.vehicle != b.vehicle or
            a.hist is not b.hist or a.motion is not b.motion or a.topology is not b.topology or
            (self.traffic == "recent" and a.recent != b.recent)):
            return None
        return set() if a.event == b.event else self.event_edges | previous.event_edges

    def row(self, state):
        node,layer = state
        if node.startswith("site:") or layer == self.layers:
            return {}
        first = node.startswith("start:")
        edge = node[6:] if first else node
        remaining = self.layers-layer
        if self.lower.get(edge,math.inf) > remaining:
            return {}
        start = self.field.issue+layer*self.step
        lookup = start+(self.insertion if first else 0.)
        event = self.field.event
        active = edge in self.event_edges and event["on"] <= lookup < event["off"]
        use_recent = self.traffic == "recent" and lookup < self.recent_until
        epoch = (int(lookup//self.period),use_recent,active)
        costs = self.cache.get((node,epoch))
        if costs is None:
            self.misses += 1
            costs = []
            for child,end,_,_ in self.moves[edge]:
                road,via,wait,samples,_ = self.field.movement(
                    edge,child if end is None else None,start,self.traffic,"motion",end,first)
                costs.append((snap(road+via+wait,self.step)//self.step,samples))
            self.cache[node,epoch] = costs
        else:
            self.hits += 1
        result = {}
        for (child,end,_,_),(duration,samples) in zip(self.moves[edge],costs):
            if duration > remaining or (end is None and self.lower.get(child,math.inf) > remaining-duration):
                continue
            arc = self.footprint.move_ids[node,child]*(self.layers+1)+layer
            result[arc] = ((child,layer+duration),samples)
        return result

    def expand(self, roots, limits):
        states = set(roots)
        buckets = [list(roots), *([] for _ in range(self.layers))]
        arcs, terminals = [], []
        for bucket in buckets:
            for state in bucket:
                node,_ = state
                if node.startswith("site:"):
                    terminals.append((state,int(node[5:])))
                for arc,(target,samples) in self.row(state).items():
                    arcs.append((arc,state,target,samples))
                    if target not in states:
                        states.add(target)
                        buckets[target[1]].append(target)
                enforce(limits,len(states),len(arcs))
        return states,arcs,terminals


def enforce(limits, states, arcs):
    if states > limits["max_index_states"] or arcs > limits["max_index_arcs"]:
        raise IndexLimit(states,arcs)


def build_graph_only(footprint, field, origins, budget, step, limits, *, traffic="historical"):
    """Expand and compile a reachable OnlineGraph without constructing an Index.

    Used by on-demand exact baselines and prepared-graph experiments so they
    never pay (or share) index construction they do not use.
    """
    start = perf_counter_ns()
    origins_map = {edge: ("start:" + edge, 0) for edge in sorted(origins)}
    roots = set(origins_map.values())
    view = CostView(footprint, field, step, budget, traffic)
    grid = Grid(field.issue, field.issue + budget, step,
                round(field.vehicle["capacity_wh"] * field.units),
                int(field.config["reserve_wh"] * field.units))
    field_ms = millis(start)
    start = perf_counter_ns()
    states, arcs, terminals = view.expand(roots, limits)
    expand_ms = millis(start)
    start = perf_counter_ns()
    keys = sorted(states, key=lambda state: (state[1], state[0]))
    ids = {key: i for i, key in enumerate(keys)}
    sources = {edge: ids[key] for edge, key in origins_map.items()}
    id_ms = millis(start)
    start = perf_counter_ns()
    graph = OnlineGraph(grid, keys,
                        (Arc(i, ids[a], ids[b], s) for i, a, b, s in arcs),
                        ((ids[key], site) for key, site in terminals))
    compile_ms = millis(start)
    return {
        "graph": graph,
        "view": view,
        "sources": sources,
        "ids": ids,
        "roots": roots,
        "grid": grid,
        "components_ms": {
            "forecast_preparation_ms": field_ms,
            "graph_generation_ms": expand_ms,
            "id_mapping_ms": id_ms,
            "mutation_ms": compile_ms,
            "solver_setup_ms": 0.0,
        },
        "elapsed_ms": field_ms + expand_ms + id_ms + compile_ms,
        "states": len(keys),
        "arcs": len(graph.arcs),
        "cache_hits": view.hits,
        "cache_misses": view.misses,
    }


def graph_signature(graph):
    """Canonical live content for comparing independently built current graphs.

    OnlineIndex may retain unreachable isolate states after local edits; those
    orphans are ignored. Arc IDs, endpoints (state keys), samples and live
    terminals must match a fresh expand/compile of the same field.
    """
    states = list(graph.states)
    arcs = sorted(
        (arc.arc.id, states[arc.arc.source], states[arc.arc.target], tuple(arc.arc.samples))
        for arc in graph.arcs.values()
    )
    terminals = sorted(
        (states[i], site)
        for i, sites in enumerate(graph.terminals)
        for site in sites
    )
    return (tuple(arcs), tuple(terminals),
            graph.grid.capacity_wh, graph.grid.reserve_wh)


class OnlineIndex:
    """Issue-specific reachable graph and exact index with causal state migration."""

    def __init__(self, footprint, field, origins, budget, step, limits, *, k=2, all_sites=False, traffic="historical"):
        start = perf_counter_ns()
        self.footprint, self.limits = footprint,limits
        self.budget,self.step = budget,step
        self.origins = {edge:("start:"+edge,0) for edge in sorted(origins)}
        self.roots = set(self.origins.values())
        self.view = CostView(footprint,field,step,budget,traffic)
        self.grid = Grid(field.issue,field.issue+budget,step,round(field.vehicle["capacity_wh"]*field.units),
                         int(field.config["reserve_wh"]*field.units))
        field_ms = millis(start)
        start = perf_counter_ns()
        states,arcs,terminals = self.view.expand(self.roots,limits)
        expand_ms = millis(start)
        start = perf_counter_ns()
        keys = sorted(states,key=lambda state:(state[1],state[0]))
        self.ids = {key:i for i,key in enumerate(keys)}
        self.by_node = defaultdict(list)
        for key in keys:
            self.by_node[key[0]].append(key)
        self.sources = {edge:self.ids[key] for edge,key in self.origins.items()}
        id_ms = millis(start)
        del states
        start = perf_counter_ns()
        graph = OnlineGraph(self.grid,keys,(Arc(i,self.ids[a],self.ids[b],s) for i,a,b,s in arcs),
                            ((self.ids[key],site) for key,site in terminals))
        compile_ms = millis(start)
        del arcs
        start = perf_counter_ns()
        self.index = Index(graph,k,all_sites=all_sites)
        self.build = {"static_field_ms":field_ms,"expansion_ms":expand_ms,"identifiers_ms":id_ms,
                      "compile_ms":compile_ms,"labels_ms":millis(start),"cache_hits":self.view.hits,
                      "cache_misses":self.view.misses,"states":len(keys),"arcs":len(graph.arcs)}

    def _append(self, missing):
        keys = sorted(missing,key=lambda state:(state[1],state[0]))
        graph = self.index.graph
        for i,key in enumerate(keys,len(graph.states)):
            self.ids[key] = i
            self.by_node[key[0]].append(key)
        if keys:
            graph.append_isolates(keys)
            self.index.rows.extend({} for _ in keys)
            # Isolate registration bumps graph.revision for digest invalidation;
            # keep Index revision aligned before the subsequent batch apply.
            self.index._revision = graph.revision

    def _delta(self, view, changed):
        graph = self.index.graph
        delta, visited, new, deletes, terminals = defaultdict(int),set(),[],[],[]
        pending, scheduled, missing = [],set(),set()

        def mark(key):
            if key not in scheduled:
                scheduled.add(key)
                heappush(pending,(key[1],key[0]))

        def incoming(key):
            ident = self.ids.get(key)
            return sum(graph.predecessors[ident].values()) if ident is not None else 0

        for edge in changed:
            for node in (edge,"start:"+edge):
                for key in self.by_node.get(node,()):
                    if key in self.roots or incoming(key):
                        mark(key)
        while pending:
            layer,node = heappop(pending)
            key = node,layer
            visited.add(key)
            ident = self.ids.get(key)
            count = incoming(key)
            live = key in self.roots or count+delta[key] > 0
            if live and ident is None:
                missing.add(key)
                enforce(self.limits,len(graph.states)+len(missing),len(graph.arcs))
            if node.startswith("site:"):
                if live != bool(count):
                    terminals.append((key,int(node[5:]),live))
                continue
            prior = graph.outgoing[ident] if ident is not None else {}
            updated = view.row(key) if live else {}
            for arc_id,item in prior.items():
                arc = item.arc
                target = graph.states[arc.target]
                replacement = updated.get(arc_id)
                if replacement is None or replacement[0] != target:
                    delta[target] -= 1
                    mark(target)
                if replacement is None:
                    deletes.append(arc_id)
            for arc_id,(target,samples) in updated.items():
                old = prior.get(arc_id)
                old_target = graph.states[old.arc.target] if old is not None else None
                if old_target != target:
                    delta[target] += 1
                    mark(target)
                if old_target != target or old.arc.samples != samples:
                    new.append((arc_id,key,target,samples))
        enforce(self.limits,len(graph.states)+len(missing),
                len(graph.arcs)-len(deletes)+sum(i not in graph.arcs for i,*_ in new))
        return missing,new,deletes,terminals,len(visited)

    def _scan(self, view):
        graph = self.index.graph
        states,arcs,terminals = view.expand(self.roots,self.limits)
        missing = states-self.ids.keys()
        enforce(self.limits,len(graph.states)+len(missing),len(arcs))
        seen = set()
        new = []
        for arc_id,key,target,samples in arcs:
            seen.add(arc_id)
            old = graph.arcs.get(arc_id)
            if old is None or graph.states[old.arc.target] != target or old.arc.samples != samples:
                new.append((arc_id,key,target,samples))
        before = {(graph.states[i],site) for i,sites in enumerate(graph.terminals) for site in sites}
        after = set(terminals)
        flags = [(key,site,False) for key,site in before-after]+[(key,site,True) for key,site in after-before]
        return missing,new,list(graph.arcs.keys()-seen),flags,len(states)

    def update(self, field, *, traffic="historical", rebuild=False):
        graph = self.index.graph
        if (field.issue != self.grid.start_s or round(field.vehicle["capacity_wh"]*field.units) != self.grid.capacity_wh
            or int(field.config["reserve_wh"]*field.units) != self.grid.reserve_wh
            or field.topology is not self.footprint.topology):
            raise ValueError("new issue, battery or topology requires a new request")
        start = perf_counter_ns()
        view = CostView(self.footprint,field,self.step,self.budget,traffic)
        affected = view.dependencies(self.view)
        field_ms = millis(start)
        start = perf_counter_ns()
        missing,upsert,delete,flags,visited = self._delta(view,affected) if affected is not None else self._scan(view)
        discovery_ms = millis(start)
        start = perf_counter_ns()
        self._append(missing)
        batch = Batch(tuple(Arc(i,self.ids[a],self.ids[b],s) for i,a,b,s in upsert),tuple(sorted(delete)),
                      tuple(sorted((self.ids[key],site,on) for key,site,on in flags)))
        mapping_ms = millis(start)
        start = perf_counter_ns()
        stats = self.index.apply(batch,rebuild=rebuild,diagnostics=False)
        index_ms = millis(start)
        self.view = view
        return {
            "field_ms":field_ms,"discovery_ms":discovery_ms,"mapping_ms":mapping_ms,"index_ms":index_ms,
            "mutation_ms":graph.mutation_ms,"label_ms":max(0.,index_ms-graph.mutation_ms),
            "changed_source_edges":None if affected is None else len(affected),
            "changed_physical_movements":len({i//(view.layers+1) for i,*_ in upsert} |
                                              {i//(view.layers+1) for i in delete}),
            "scanned_states":visited,"added_states":len(missing),"states":len(graph.states),"arcs":len(graph.arcs),
            "cache_hits":view.hits,"cache_misses":view.misses,"mode":"local" if affected is not None else "scan",
            **asdict(stats),
        }

    def query(self):
        return queries(self.index,self.sources,self.view.field.units)


class OnlineGraphMaintainer:
    """Issue-specific reachable graph maintenance without Index construction.

    Uses the same causal discovery/mapping/mutation pipeline as ``OnlineIndex``
    but applies graph batches directly (no label rows, no index repair/rebuild).
    """

    def __init__(self, footprint, field, origins, budget, step, limits, *, traffic="historical"):
        start = perf_counter_ns()
        self.footprint, self.limits = footprint, limits
        self.budget, self.step = budget, step
        self.origins = {edge: ("start:" + edge, 0) for edge in sorted(origins)}
        self.roots = set(self.origins.values())
        self.view = CostView(footprint, field, step, budget, traffic)
        self.grid = Grid(
            field.issue,
            field.issue + budget,
            step,
            round(field.vehicle["capacity_wh"] * field.units),
            int(field.config["reserve_wh"] * field.units),
        )
        field_ms = millis(start)
        start = perf_counter_ns()
        states, arcs, terminals = self.view.expand(self.roots, limits)
        expand_ms = millis(start)
        start = perf_counter_ns()
        keys = sorted(states, key=lambda state: (state[1], state[0]))
        self.ids = {key: i for i, key in enumerate(keys)}
        self.by_node = defaultdict(list)
        for key in keys:
            self.by_node[key[0]].append(key)
        self.sources = {edge: self.ids[key] for edge, key in self.origins.items()}
        id_ms = millis(start)
        del states
        start = perf_counter_ns()
        self.graph = OnlineGraph(
            self.grid,
            keys,
            (Arc(i, self.ids[a], self.ids[b], s) for i, a, b, s in arcs),
            ((self.ids[key], site) for key, site in terminals),
        )
        compile_ms = millis(start)
        del arcs
        self.build = {
            "static_field_ms": field_ms,
            "expansion_ms": expand_ms,
            "identifiers_ms": id_ms,
            "compile_ms": compile_ms,
            "cache_hits": self.view.hits,
            "cache_misses": self.view.misses,
            "states": len(keys),
            "arcs": len(self.graph.arcs),
        }

    def _append(self, missing):
        keys = sorted(missing, key=lambda state: (state[1], state[0]))
        for i, key in enumerate(keys, len(self.graph.states)):
            self.ids[key] = i
            self.by_node[key[0]].append(key)
        if keys:
            self.graph.append_isolates(keys)

    def _delta(self, view, changed):
        graph = self.graph
        delta, visited, new, deletes, terminals = defaultdict(int), set(), [], [], []
        pending, scheduled, missing = [], set(), set()

        def mark(key):
            if key not in scheduled:
                scheduled.add(key)
                heappush(pending, (key[1], key[0]))

        def incoming(key):
            ident = self.ids.get(key)
            return sum(graph.predecessors[ident].values()) if ident is not None else 0

        for edge in changed:
            for node in (edge, "start:" + edge):
                for key in self.by_node.get(node, ()):
                    if key in self.roots or incoming(key):
                        mark(key)
        while pending:
            layer, node = heappop(pending)
            key = node, layer
            visited.add(key)
            ident = self.ids.get(key)
            count = incoming(key)
            live = key in self.roots or count + delta[key] > 0
            if live and ident is None:
                missing.add(key)
                enforce(self.limits, len(graph.states) + len(missing), len(graph.arcs))
            if node.startswith("site:"):
                if live != bool(count):
                    terminals.append((key, int(node[5:]), live))
                continue
            prior = graph.outgoing[ident] if ident is not None else {}
            updated = view.row(key) if live else {}
            for arc_id, item in prior.items():
                arc = item.arc
                target = graph.states[arc.target]
                replacement = updated.get(arc_id)
                if replacement is None or replacement[0] != target:
                    delta[target] -= 1
                    mark(target)
                if replacement is None:
                    deletes.append(arc_id)
            for arc_id, (target, samples) in updated.items():
                old = prior.get(arc_id)
                old_target = graph.states[old.arc.target] if old is not None else None
                if old_target != target:
                    delta[target] += 1
                    mark(target)
                if old_target != target or old.arc.samples != samples:
                    new.append((arc_id, key, target, samples))
        enforce(
            self.limits,
            len(graph.states) + len(missing),
            len(graph.arcs) - len(deletes) + sum(i not in graph.arcs for i, *_ in new),
        )
        return missing, new, deletes, terminals, len(visited)

    def _scan(self, view):
        graph = self.graph
        states, arcs, terminals = view.expand(self.roots, self.limits)
        missing = states - self.ids.keys()
        enforce(self.limits, len(graph.states) + len(missing), len(arcs))
        seen = set()
        new = []
        for arc_id, key, target, samples in arcs:
            seen.add(arc_id)
            old = graph.arcs.get(arc_id)
            if old is None or graph.states[old.arc.target] != target or old.arc.samples != samples:
                new.append((arc_id, key, target, samples))
        before = {(graph.states[i], site) for i, sites in enumerate(graph.terminals) for site in sites}
        after = set(terminals)
        flags = [(key, site, False) for key, site in before - after] + [
            (key, site, True) for key, site in after - before
        ]
        return missing, new, list(graph.arcs.keys() - seen), flags, len(states)

    def update(self, field, *, traffic="historical"):
        graph = self.graph
        if (
            field.issue != self.grid.start_s
            or round(field.vehicle["capacity_wh"] * field.units) != self.grid.capacity_wh
            or int(field.config["reserve_wh"] * field.units) != self.grid.reserve_wh
            or field.topology is not self.footprint.topology
        ):
            raise ValueError("new issue, battery or topology requires a new request")
        start = perf_counter_ns()
        view = CostView(self.footprint, field, self.step, self.budget, traffic)
        affected = view.dependencies(self.view)
        field_ms = millis(start)
        start = perf_counter_ns()
        missing, upsert, delete, flags, visited = (
            self._delta(view, affected) if affected is not None else self._scan(view)
        )
        discovery_ms = millis(start)
        start = perf_counter_ns()
        self._append(missing)
        batch = Batch(
            tuple(Arc(i, self.ids[a], self.ids[b], s) for i, a, b, s in upsert),
            tuple(sorted(delete)),
            tuple(sorted((self.ids[key], site, on) for key, site, on in flags)),
        )
        mapping_ms = millis(start)
        start = perf_counter_ns()
        dirty, changed_arcs, changed_terminals = graph.apply(batch)
        mutation_ms = millis(start)
        self.view = view
        return {
            "field_ms": field_ms,
            "discovery_ms": discovery_ms,
            "mapping_ms": mapping_ms,
            "mutation_ms": mutation_ms,
            "changed_source_edges": None if affected is None else len(affected),
            "changed_physical_movements": len(
                {i // (view.layers + 1) for i, *_ in upsert}
                | {i // (view.layers + 1) for i in delete}
            ),
            "scanned_states": visited,
            "added_states": len(missing),
            "states": len(graph.states),
            "arcs": len(graph.arcs),
            "cache_hits": view.hits,
            "cache_misses": view.misses,
            "mode": "local" if affected is not None else "scan",
            "changed_arcs": changed_arcs,
            "changed_terminals": changed_terminals,
            "dirty_states": len(dirty),
            # Exact dirty source set for selective baselines (flagship Phase 0.3).
            "dirty": sorted(dirty),
        }
