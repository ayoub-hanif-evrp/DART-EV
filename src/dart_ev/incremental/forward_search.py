"""Strong exact on-demand comparators for the two query contracts.

Forward comparator (Prompt §3.2): at identical location/time a larger feasible
battery dominates a smaller one, because the ordered signed-sample battery
transition is monotone under capacity clipping and all other dynamics are
independent of battery.  One maximal battery label per state, propagated once
in increasing time order over the DAG, therefore certifies exactly the set of
distinct sites reachable at a given starting charge.

Each arc's ordered-sample transition has the closed form
``after = min(cap, battery - shift)`` on its feasible domain
``battery >= requirement(reserve)``: every step ``x -> min(C, x - d)`` has the
form ``min(K, x - s)`` and this form is closed under composition.  The
requirement threshold is the arc's compiled inverse evaluated at the reserve,
so checking it enforces every intermediate sample's reserve.  This is exact
on the same finite model; it is not a net-energy approximation.

Threshold contract: the number of distinct reachable sites is nondecreasing
in starting charge, so the smallest charge reaching at least ``j`` sites is
found by binary search over integer Wh, sharing one cache of site-set
evaluations across all ranks ``j = 1..k``.  A site's own threshold is the
rank value at which it first appears; minimality follows because it is absent
at threshold-1.  Witnesses are reconstructed from predecessor pointers of the
propagation at that site's threshold and independently replayed.

Demand-driven backward comparator: the same recurrence as the index, but
rows are computed only for states reachable from the requested origin
(iterative post-order traversal), memoized across queries and invalidated
whenever the graph revision changes.
"""

from bisect import bisect_left

from .energy import INF, reverse_steps
from .index import Label, _order

def forward_transform(samples, capacity, reserve):
    """Return (shift, cap, requirement) for one arc's exact battery map."""
    # The clipping bound follows K_i = min(capacity, K_{i-1} - d_i) from a
    # truly unbounded K_0.  Seeding it with a finite constant (formerly
    # 1 << 62) corrupts the map for legal samples near the integer limit
    # (up to 2**63 - 1 per sample): the bound went negative and silently
    # destroyed reachable labels.  Python integers are exact, so keep the
    # unbounded start symbolic (None) instead.
    shift, cap = 0, None
    for demand in samples:
        cap = capacity if cap is None else min(capacity, cap - demand)
        shift += demand
    requirement = reverse_steps(samples, reserve, capacity, reserve)
    return shift, cap, requirement


def replay_arcs(graph, source, battery, arc_ids):
    """Independently replay a witness path forward, sample by sample."""
    grid = graph.grid
    if not grid.reserve_wh <= battery <= grid.capacity_wh:
        raise ValueError("witness battery outside [reserve, capacity]")
    state, minimum, charge = source, battery, battery
    for arc_id in arc_ids:
        movement = graph.outgoing[state].get(arc_id)
        if movement is None:
            raise ValueError("witness arc does not leave the current state")
        arc = movement.arc
        for demand in arc.samples:
            charge -= demand
            if charge < grid.reserve_wh:
                raise ValueError("witness violates the reserve")
            charge = min(charge, grid.capacity_wh)
            minimum = min(minimum, charge)
        state = arc.target
    return {
        "terminal_state": state,
        "arrival_s": grid.time(graph.states[state][1]),
        "minimum_wh": minimum,
        "final_wh": charge,
    }


class ForwardModel:
    """Precomputed per-arc forward transforms for one graph revision."""

    def __init__(self, graph):
        self.graph = graph
        self.revision = graph.revision
        grid = graph.grid
        self.capacity, self.reserve = grid.capacity_wh, grid.reserve_wh
        # Increasing-time order: every arc strictly advances the layer.
        self.ascending = tuple(sorted(range(len(graph.states)), key=lambda s: (graph.states[s][1], s)))
        self.outgoing = [[] for _ in graph.states]
        for state in range(len(graph.states)):
            for movement in graph.outgoing[state].values():
                arc = movement.arc
                shift, cap, requirement = forward_transform(arc.samples, self.capacity, self.reserve)
                self.outgoing[state].append((arc.target, arc.id, shift, cap, requirement))
        self.terminals = [tuple(sorted(sites)) for sites in graph.terminals]
        self._set_cache = {}
        self._prop_cache = {}

    def _check(self):
        if self.revision != self.graph.revision:
            raise ValueError("forward model does not match the current graph revision")

    def propagate(self, source, battery, k=None):
        """One maximal label per state. Returns (labels, predecessors, sites).

        ``sites`` maps each certified distinct site to its terminal state.
        With ``k`` given, stops as soon as k sites are certified (states are
        processed in increasing time, so witnesses remain valid).
        """
        self._check()
        if not self.reserve <= battery <= self.capacity:
            return {}, {}, {}
        labels = {source: battery}
        predecessors = {}
        sites = {}
        get = labels.get
        for state in self.ascending:
            charge = get(state)
            if charge is None:
                continue
            for site in self.terminals[state]:
                if site not in sites:
                    sites[site] = state
            if k is not None and len(sites) >= k:
                break
            for target, arc_id, shift, cap, requirement in self.outgoing[state]:
                if requirement is INF or charge < requirement:
                    continue
                after = charge - shift
                if after > cap:
                    after = cap
                if after > get(target, -1):
                    labels[target] = after
                    predecessors[target] = (state, arc_id)
        return labels, predecessors, sites

    def sites_at(self, battery, source):
        key = (source, battery)
        cached = self._set_cache.get(key)
        if cached is None:
            _, _, sites = self.propagate(source, battery)
            cached = frozenset(sites)
            self._set_cache[key] = cached
            self._prop_cache[key] = sites
        return cached

    def witness(self, source, battery, site):
        """Reconstruct and independently replay one site's witness path."""
        labels, predecessors, sites = self.propagate(source, battery)
        if site not in sites:
            raise ValueError("site is not reachable at this battery")
        state, arc_ids = sites[site], []
        while state != source:
            state, arc_id = predecessors[state]
            arc_ids.append(arc_id)
        arc_ids.reverse()
        replay = replay_arcs(self.graph, source, battery, arc_ids)
        if replay["terminal_state"] != sites[site] or site not in self.graph.terminals[sites[site]]:
            raise ValueError("witness does not terminate at the claimed site")
        return {
            "site": site,
            "threshold_wh": battery,
            "arc_ids": arc_ids,
            **replay,
        }

    def known_charge(self, source, battery, k, *, witnesses=True):
        """Known-charge contract: at least k distinct reachable sites?"""
        _, _, sites = self.propagate(source, battery, k=k if witnesses else None)
        found = sorted(sites)[:k] if sites else []
        # Certification count must use the capped propagation semantics:
        # ``found`` holds the first k certified sites in time order of their
        # terminal states, sorted here by site ID for a stable reply.
        return {
            "status": "ok" if len(sites) >= k else "unreachable",
            "k": k,
            "reachable_sites": found,
            "n_reachable_capped": min(len(sites), k),
            "witnesses": [self.witness(source, battery, site) for site in found] if witnesses else [],
        }

    def rank_thresholds(self, source, k):
        """Threshold contract via shared-cache binary search over ranks.

        Returns a list of ``{site, threshold_wh, witness}`` sorted by
        (threshold, site), with the finite prefix truncated at k sites.
        """
        full = self.sites_at(self.capacity, source)
        thresholds = []
        found_sites = set()
        for rank in range(1, k + 1):
            if len(self.sites_at(self.capacity, source)) < rank:
                break
            lo, hi = self.reserve, self.capacity
            while lo < hi:
                middle = (lo + hi) // 2
                if len(self.sites_at(middle, source)) >= rank:
                    hi = middle
                else:
                    lo = middle + 1
            value = lo
            below = self.sites_at(value - 1, source) if value > self.reserve else frozenset()
            for site in sorted(self.sites_at(value, source) - below):
                if site in found_sites:
                    continue
                found_sites.add(site)
                thresholds.append(
                    {
                        "site": site,
                        "threshold_wh": value,
                        "witness": self.witness(source, value, site),
                    }
                )
                if len(thresholds) >= k:
                    break
            if len(thresholds) >= k:
                break
        thresholds.sort(key=lambda row: (row["threshold_wh"], row["site"]))
        return thresholds[:k]


class DemandDrivenBackward:
    """Backward recurrence evaluated only on the origin-reachable subgraph."""

    def __init__(self, graph, k):
        self.graph = graph
        self.k = k
        self.rows = {}
        self._revision = graph.revision

    def _sync(self):
        if self._revision != self.graph.revision:
            self.rows.clear()
            self._revision = self.graph.revision

    def _row(self, state):
        graph, reserve = self.graph, self.graph.grid.reserve_wh
        candidates = {site: Label(site, reserve, None) for site in graph.terminals[state]}
        for movement in graph.outgoing[state].values():
            arc = movement.arc
            for child in self.rows[arc.target].values():
                need = movement.inverse.requirement(child.need_wh)
                if need is INF:
                    continue
                old = candidates.get(child.site)
                if old is None or need < old.need_wh or (
                    need == old.need_wh and old.arc_id is not None and arc.id < old.arc_id
                ):
                    candidates[child.site] = Label(child.site, need, arc.id)
        if len(candidates) > self.k:
            from heapq import nsmallest

            return {item.site: item for item in nsmallest(self.k, candidates.values(), key=_order)}
        return candidates

    def _ensure(self, source):
        self._sync()
        if source in self.rows:
            return
        # Iterative post-order over the reachable subgraph (no recursion).
        seen, order, stack = set(), [], [source]
        while stack:
            state = stack.pop()
            if state in seen:
                continue
            seen.add(state)
            order.append(state)
            for movement in self.graph.outgoing[state].values():
                if movement.arc.target not in seen:
                    stack.append(movement.arc.target)
        # Decreasing time: children (later layers) before their predecessors.
        for state in sorted(order, key=lambda s: self.graph.rank[s]):
            if state not in self.rows:
                self.rows[state] = self._row(state)

    def labels(self, source):
        self._ensure(source)
        from heapq import nsmallest

        return nsmallest(self.k, self.rows[source].values(), key=_order)

    def thresholds(self, source):
        return [(label.need_wh, label.site) for label in self.labels(source)]

    def witness(self, source, site):
        self._ensure(source)
        graph, state = self.graph, source
        label = self.rows[state].get(site)
        if label is None:
            raise ValueError("site has no demand-driven label at this state")
        battery, initial, minimum, arc_ids = label.need_wh, label.need_wh, label.need_wh, []
        while label.arc_id is not None:
            movement = graph.outgoing[state].get(label.arc_id)
            if movement is None:
                raise ValueError("stale witness arc")
            arc = movement.arc
            for sample in arc.samples:
                battery = min(graph.grid.capacity_wh, battery - sample)
                minimum = min(minimum, battery)
                if battery < graph.grid.reserve_wh:
                    raise ValueError("infeasible witness trace")
            arc_ids.append(arc.id)
            state = arc.target
            label = self.rows[state].get(site)
            if label is None or battery < label.need_wh:
                raise ValueError("stale witness successor")
        if site not in graph.terminals[state]:
            raise ValueError("stale witness terminal")
        return {
            "site": site,
            "threshold_wh": initial,
            "arc_ids": arc_ids,
            "terminal_state": state,
            "arrival_s": graph.grid.time(graph.states[state][1]),
            "minimum_wh_at_threshold": minimum,
            "final_wh_at_threshold": battery,
        }


def path_threshold(graph, source, arc_ids):
    """Exact minimum starting charge for one fixed arc path (menu pricing)."""
    grid = graph.grid
    # Resolve the state sequence first so reversed pricing follows the path.
    state, sequence = source, []
    for arc_id in arc_ids:
        movement = graph.outgoing[state].get(arc_id)
        if movement is None:
            raise ValueError("menu path arc does not leave the current state")
        sequence.append(movement.arc)
        state = movement.arc.target
    need = grid.reserve_wh
    for arc in reversed(sequence):
        need = reverse_steps(arc.samples, need, grid.capacity_wh, grid.reserve_wh)
        if need is INF:
            return INF, state
    return need, state


def earliest_site_path(graph, source, site, banned=frozenset()):
    """Earliest-arrival (smallest terminal layer) path to a site on the DAG.

    Arc traversal itself defines arrival through layers, so a layer-ordered
    reachability sweep with predecessor pointers yields an earliest path.
    ``banned`` arc IDs are excluded (used to diversify a small route menu).
    """
    ascending = sorted(range(len(graph.states)), key=lambda s: (graph.states[s][1], s))
    parents = {source: None}
    for state in ascending:
        if state not in parents:
            continue
        if site in graph.terminals[state]:
            arc_ids, cursor = [], state
            while parents[cursor] is not None:
                cursor, arc_id = parents[cursor]
                arc_ids.append(arc_id)
            return state, arc_ids[::-1]
        for movement in graph.outgoing[state].values():
            arc = movement.arc
            if arc.id not in banned and arc.target not in parents:
                parents[arc.target] = (state, arc.id)
    return None, []


def menu_site_paths(graph, source, sites, paths_per_site=3):
    """Up to ``paths_per_site`` earliest/distinct-arc paths per site (menu)."""
    menu = {}
    for site in sites:
        banned, paths = set(), []
        for _ in range(paths_per_site):
            terminal, arc_ids = earliest_site_path(graph, source, site, frozenset(banned))
            if terminal is None:
                break
            paths.append(arc_ids)
            if not arc_ids:
                break
            banned.update(arc_ids)
        if paths:
            menu[site] = paths
    return menu


def menu_thresholds(graph, source, menu):
    """Price every menu path exactly; return the best threshold per site."""
    priced = {}
    for site, paths in menu.items():
        best = INF
        for arc_ids in paths:
            need, _ = path_threshold(graph, source, arc_ids)
            if need is not INF and (best is INF or need < best):
                best = need
        if best is not INF:
            priced[site] = best
    return priced
