"""Implicit fine-grid reference model (STEP 14R-B / 14R-C0).

Generates legal fine-grid successors on demand from a ``CostView`` without
eagerly constructing the full reachable ``Graph``.

**Physical identity:** certificates and equivalence use ``(location, layer)``.
Integer IDs are session-local discovery order and are **not** portable across
independently constructed models (STEP 14R-C0.3).
"""

from __future__ import annotations

from dataclasses import dataclass

from dart_ev.certified.reference_model import FineSuccessor
from dart_ev.incremental import Arc, Graph
from dart_ev.incremental.energy import Inverse
from dart_ev.incremental.schema import digest as schema_digest


IMPLICIT_MODEL_KIND = "implicit_fine_grid_v1"
MOVEMENT_GENERATOR_SEMANTICS = "costview_row_v1"


class ImplicitInputMutationError(RuntimeError):
    """Raised when CostView/field inputs change under a frozen implicit model."""


@dataclass
class ImplicitGenerationStats:
    """Instruments discovery — not the fraction of a pre-built graph."""

    successor_calls: int = 0
    movements_evaluated: int = 0
    states_allocated: int = 0
    inverses_compiled: int = 0
    discovered_graph_builds: int = 0


class ImplicitFineGridModel:
    """On-demand fine G* over ``CostView.row``; no hidden full expand."""

    states_complete = False  # n_states() is discovery-dependent

    def __init__(self, view, roots, grid, *, revision=0):
        self.view = view
        self.grid = grid
        self._revision = int(revision)
        self._key_to_id: dict[tuple, int] = {}
        self._id_to_key: list[tuple] = []
        self._outgoing: dict[int, dict[int, FineSuccessor]] = {}
        self._evaluated: set[int] = set()
        self.stats = ImplicitGenerationStats()
        self._site_inventory = frozenset(
            site for site, _ in view.footprint.stations.values()
        )
        for key in roots:
            self._allocate(tuple(key))
        self.stats.states_allocated = len(self._id_to_key)
        self._root_keys = tuple(sorted(tuple(k) for k in roots))
        self._digest = None
        self._input_fingerprint = self._compute_input_fingerprint()

    # --- identity / inventory ---

    @property
    def revision(self):
        return self._revision

    @property
    def capacity_wh(self):
        return self.grid.capacity_wh

    @property
    def reserve_wh(self):
        return self.grid.reserve_wh

    @property
    def site_inventory(self):
        return self._site_inventory

    def n_states(self):
        """States discovered so far (not |G*|)."""
        return len(self._id_to_key)

    def layer(self, state):
        return self._id_to_key[int(state)][1]

    def location(self, state):
        return self._id_to_key[int(state)][0]

    def physical_key(self, state):
        return self._id_to_key[int(state)]

    def id_to_physical_map(self):
        """Portable mapping: internal id → physical key for this session."""
        return {i: key for i, key in enumerate(self._id_to_key)}

    def state_id(self, key):
        key = tuple(key)
        if key not in self._key_to_id:
            raise KeyError(f"undiscovered state {key!r}")
        return self._key_to_id[key]

    def _allocate(self, key):
        key = tuple(key)
        if key in self._key_to_id:
            return self._key_to_id[key]
        sid = len(self._id_to_key)
        self._key_to_id[key] = sid
        self._id_to_key.append(key)
        self.stats.states_allocated = len(self._id_to_key)
        return sid

    def site_terminal_layer_index(self):
        """Discovery-independent admissible max layer per inventory site.

        Uses the fine deadline layer count as a safe over-approximation: a
        charging terminal cannot appear after the deadline grid. Never claims
        undiscovered terminals are unreachable (14R-C0.1).
        """
        max_layer = int(self.view.layers)
        return {int(site): max_layer for site in self._site_inventory}

    def _invalidate_derived(self):
        """Drop movement/successor caches so they cannot bind a new digest."""
        self._outgoing.clear()
        self._evaluated.clear()
        self._digest = None
        view = getattr(self, "view", None)
        cache = getattr(view, "cache", None)
        if isinstance(cache, dict):
            cache.clear()

    def bump_revision(self, *, reason="input_mutation"):
        """Invalidate derived caches and identity after an intentional update."""
        self._invalidate_derived()
        self._revision += 1
        self._input_fingerprint = self._compute_input_fingerprint()
        self._digest = self._input_fingerprint
        return self._revision

    def _assert_inputs_frozen(self):
        live = self._compute_input_fingerprint()
        if live != self._input_fingerprint:
            self._invalidate_derived()
            raise ImplicitInputMutationError(
                "ImplicitFineGridModel inputs mutated after construction; "
                "derived successor caches were invalidated and must not be "
                "rebound to a new digest. Call bump_revision() only after an "
                "intentional, proved update."
            )

    def _compute_input_fingerprint(self):
        top = self.view.footprint.topology
        field = self.view.field
        roads = {
            e: [float(row[0]), float(row[1]), list(row[2]), int(row[3]) if len(row) > 3 else 1]
            for e, row in sorted(top["roads"].items())
        }
        turns = {
            e: {c: list(v) for c, v in sorted(ch.items())}
            for e, ch in sorted(top.get("turns", {}).items())
        }
        stations = [
            {
                "edge": s.get("edge"),
                "arrival_pos_m": s.get("arrival_pos_m"),
                "site": s.get("site"),
            }
            for s in top.get("stations", [])
        ]
        hist = getattr(field, "hist", None) or {}
        recent = getattr(field, "recent", None) or {}
        motion = getattr(field, "motion", None) or {}
        # Tuple keys → sortable string keys for canonical hashing
        def _table_digest(table):
            rows = []
            for key, val in table.items():
                if isinstance(key, tuple):
                    k = list(key)
                else:
                    k = key
                rows.append([k, list(val) if isinstance(val, (list, tuple)) else val])
            rows.sort(key=lambda r: str(r[0]))
            return schema_digest(rows)

        payload = {
            "kind": IMPLICIT_MODEL_KIND,
            "movement_generator_semantics": MOVEMENT_GENERATOR_SEMANTICS,
            "revision": self._revision,
            "grid": [
                self.grid.start_s,
                self.grid.deadline_s,
                self.grid.step_s,
                self.grid.capacity_wh,
                self.grid.reserve_wh,
            ],
            "traffic": self.view.traffic,
            "step": self.view.step,
            "layers": self.view.layers,
            "roots": [list(k) for k in self._root_keys],
            "issue": field.issue,
            "condition": field.condition,
            "roads": roads,
            "turns": turns,
            "stations": stations,
            "config": dict(field.config),
            "vehicle": dict(field.vehicle),
            "motion": motion,
            "event": field.event,
            "units": getattr(field, "units", None),
            "hist_digest": _table_digest(hist),
            "recent_digest": _table_digest(recent),
        }
        return schema_digest(payload)

    # --- reference interface ---

    def terminals(self, state):
        node, _layer = self._id_to_key[int(state)]
        if isinstance(node, str) and node.startswith("site:"):
            return frozenset({int(node[5:])})
        return frozenset()

    def successors(self, state):
        """Evaluate ``CostView.row`` once per state; compile Inverse lazily."""
        self._assert_inputs_frozen()
        state = int(state)
        self.stats.successor_calls += 1
        if state in self._evaluated:
            yield from self._outgoing.get(state, {}).values()
            return
        key = self._id_to_key[state]
        row = self.view.row(key)
        outgoing = {}
        for arc_id, (target_key, samples) in sorted(row.items()):
            samples = tuple(samples)
            tgt = self._allocate(tuple(target_key))
            inv = Inverse.compile(samples, self.capacity_wh, self.reserve_wh)
            self.stats.inverses_compiled += 1
            succ = FineSuccessor(int(arc_id), tgt, samples, inv)
            outgoing[int(arc_id)] = succ
            self.stats.movements_evaluated += 1
        self._outgoing[state] = outgoing
        self._evaluated.add(state)
        yield from outgoing.values()

    def digest(self):
        """Canonical immutable-input identity (not |G*| contents)."""
        self._assert_inputs_frozen()
        if self._digest is None:
            self._digest = self._input_fingerprint
        return self._digest

    @property
    def graph(self):
        """Discovered-only graph — prefer ``replay_materialized`` for witnesses."""
        self.stats.discovered_graph_builds += 1
        keys = list(self._id_to_key)
        arcs = [
            Arc(succ.arc_id, src, succ.target, succ.samples)
            for src, outgoing in sorted(self._outgoing.items())
            for succ in outgoing.values()
        ]
        terminals = [
            (sid, site)
            for sid in range(len(keys))
            for site in self.terminals(sid)
        ]
        return Graph(self.grid, keys, arcs, terminals)

    def generation_report(self):
        return {
            "kind": IMPLICIT_MODEL_KIND,
            "movement_generator_semantics": MOVEMENT_GENERATOR_SEMANTICS,
            "n_states_discovered": self.n_states(),
            "n_states_evaluated": len(self._evaluated),
            "n_movements_evaluated": self.stats.movements_evaluated,
            "n_successor_calls": self.stats.successor_calls,
            "n_inverses_compiled": self.stats.inverses_compiled,
            "n_discovered_graph_builds": self.stats.discovered_graph_builds,
            "note": (
                "Discovered counts measure on-demand generation; complete exact "
                "queries may still evaluate the full reachable component. Do not "
                "cite root-only expansion as complete-query graph reduction."
            ),
        }


def make_implicit_from_view(view, origins, grid):
    """Build an implicit model rooted at ``start:edge`` origins."""
    roots = [("start:" + edge, 0) for edge in sorted(origins)]
    return ImplicitFineGridModel(view, roots, grid)


def _physical_key(model, state):
    if hasattr(model, "physical_key"):
        return model.physical_key(state)
    return (model.location(state), model.layer(state))


def successor_terminal_maps(model, source_id, *, max_expansions=None):
    """BFS expand via the model interface; return physical successor/terminal maps."""
    from collections import deque

    frontier = deque([int(source_id)])
    seen = {int(source_id)}
    expanded = 0
    succ_map = {}
    term_map = {}
    while frontier:
        if max_expansions is not None and expanded >= max_expansions:
            break
        state = frontier.popleft()
        phys = _physical_key(model, state)
        term_map[phys] = frozenset(model.terminals(state))
        outs = []
        for succ in model.successors(state):
            tgt = _physical_key(model, succ.target)
            outs.append((succ.arc_id, tgt, tuple(succ.samples)))
            if succ.target not in seen:
                seen.add(succ.target)
                frontier.append(succ.target)
        succ_map[phys] = sorted(outs)
        expanded += 1
    return succ_map, term_map, expanded


def equivalence_report(implicit: ImplicitFineGridModel, explicit_graph, source_edge):
    """Compare on-demand implicit successors/terminals to an explicit fine graph."""
    from dart_ev.certified.reference_model import GraphReferenceModel

    explicit = GraphReferenceModel(explicit_graph)
    exp_ids = {
        (explicit.location(i), explicit.layer(i)): i
        for i in range(explicit.n_states())
    }
    root_key = ("start:" + source_edge, 0)
    if root_key not in exp_ids:
        raise ValueError(f"explicit graph missing root {root_key}")
    if root_key not in implicit._key_to_id:
        raise ValueError(f"implicit model missing root {root_key}")

    imp_succ, imp_term, imp_exp = successor_terminal_maps(
        implicit, implicit.state_id(root_key)
    )
    exp_succ, exp_term, exp_exp = successor_terminal_maps(
        explicit, exp_ids[root_key]
    )
    keys_imp, keys_exp = set(imp_succ), set(exp_succ)
    missing = sorted(keys_exp - keys_imp)
    extra = sorted(keys_imp - keys_exp)
    mismatches = []
    for key in sorted(keys_imp & keys_exp):
        if imp_succ[key] != exp_succ[key]:
            mismatches.append({"key": list(key), "kind": "successors"})
        if imp_term.get(key) != exp_term.get(key):
            mismatches.append({"key": list(key), "kind": "terminals"})
    return {
        "equivalent": not missing and not extra and not mismatches,
        "n_explicit_states": explicit.n_states(),
        "n_implicit_discovered": implicit.n_states(),
        "n_implicit_expanded": imp_exp,
        "n_explicit_expanded": exp_exp,
        "n_explicit_arcs": len(explicit_graph.arcs),
        "n_implicit_movements_evaluated": implicit.stats.movements_evaluated,
        "missing_in_implicit": [list(k) for k in missing],
        "extra_in_implicit": [list(k) for k in extra],
        "mismatches": mismatches,
        "generation": implicit.generation_report(),
    }
