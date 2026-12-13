"""Certificate-preserving dynamic maintenance (STEP 10 / 14R-E).

Genuine cross-revision reuse (not cache-clear + ``solve()``):

* Classify revisions as no-op / worsening / improving / mixed.
* Revalidate witnesses by signed-sample replay; keep surviving paths in H.
* Seed the previous expanded set on a *fresh* ``MaterializedSubgraph`` and continue
  refinement (14R-H1 disclosure: complete bound tables are **not** retained across
  revisions — ``bound_tables_retained=false``).
* Analytic Inverse dominance (no battery-domain scan) for envelope membership.

Do **not** claim fully persistent dynamic certificates unless bound-table retention
is implemented and verified.

``reuse=False`` remains the static rebuild ablation. No G2/G3/G4 claims.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.certified.contracts import CertifiedRequest
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.resource_envelopes import (
    inverse_feasible,
    inverse_requirement_le,
    optimistic_inverse_envelope,
)
from dart_ev.certified.solver import solve, solve_model
from dart_ev.incremental.energy import Inverse
from dart_ev.incremental.forward_search import replay_arcs
from dart_ev.incremental.graph import Batch, Grid


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


@dataclass
class DynamicCosts:
    noop_revisions: int = 0
    nonempty_revisions: int = 0
    unsupported: int = 0
    full_clears: int = 0
    witness_revalidations: int = 0
    witness_survivals: int = 0
    witness_failures: int = 0
    envelope_membership_fail: int = 0
    envelope_membership_ok: int = 0
    invalidate_ms: float = 0.0
    refine_ms: float = 0.0
    discovery_ms: float = 0.0
    seeded_refines: int = 0
    unseeded_solves: int = 0
    worsening_revisions: int = 0
    improving_revisions: int = 0
    mixed_revisions: int = 0


@dataclass
class ForecastFamilyEnvelope:
    """Optimistic Inverse family for optional lower-bound membership (10C)."""

    reserve: int
    capacity: int
    envelope: Inverse | None = None
    n_variants: int = 0

    def observe_graph(self, graph):
        inverses = [m.inverse for m in graph.arcs.values()]
        self.n_variants = len(inverses)
        self.envelope = optimistic_inverse_envelope(inverses, self.reserve, self.capacity)

    def membership(self, graph) -> bool:
        """True only if every feasible Inverse is dominated by the stored envelope."""
        if self.envelope is None:
            return False
        if not inverse_feasible(self.envelope, self.reserve):
            return False
        for movement in graph.arcs.values():
            inv = movement.inverse
            if not inverse_feasible(inv, self.reserve):
                continue
            if not inverse_requirement_le(
                self.envelope, inv, self.reserve, self.capacity
            ):
                return False
        return True


def classify_batch(graph, batch: Batch) -> str:
    """Classify a batch against the *current* graph (call before ``apply``).

    Uses analytic Inverse comparisons (Prop. E1 / 14R-E). New arcs and new
    terminals are improving; deletions and terminal removals are worsening;
    rewires and incomparable sample maps are mixed.
    """
    reserve, cap = graph.grid.reserve_wh, graph.grid.capacity_wh
    worsen = False
    improve = False
    if batch.delete:
        worsen = True
    for state, site, enabled in batch.terminals:
        present = site in graph.terminals[int(state)]
        if enabled and not present:
            improve = True
        elif (not enabled) and present:
            worsen = True
    for arc in batch.upsert:
        new = Inverse.compile(arc.samples, cap, reserve)
        old_m = graph.arcs.get(arc.id)
        if old_m is None:
            improve = True
            continue
        old_arc = old_m.arc
        if old_arc.source != arc.source or old_arc.target != arc.target:
            worsen = True
            improve = True
            continue
        old = old_m.inverse
        old_le_new = inverse_requirement_le(old, new, reserve, cap)
        new_le_old = inverse_requirement_le(new, old, reserve, cap)
        if old_le_new and new_le_old:
            continue
        if old_le_new:
            worsen = True
        elif new_le_old:
            improve = True
        else:
            worsen = True
            improve = True
    if worsen and improve:
        return "mixed"
    if worsen:
        return "worsening"
    if improve:
        return "improving"
    return "noop"


def check_supported_session(graph, baseline_grid: Grid) -> str | None:
    """Return UNSUPPORTED reason if grid semantics changed; else None."""
    g = graph.grid
    b = baseline_grid
    if (
        g.start_s != b.start_s
        or g.deadline_s != b.deadline_s
        or g.step_s != b.step_s
        or g.capacity_wh != b.capacity_wh
        or g.reserve_wh != b.reserve_wh
    ):
        return "UNSUPPORTED_GRID_SEMANTICS"
    return None


@dataclass
class DynamicCertifiedSession:
    """Session-scoped dynamic certified solver over one mutable ``Graph``."""

    graph: object
    request: CertifiedRequest
    reuse: bool = True
    costs: DynamicCosts = field(default_factory=DynamicCosts)
    _baseline_grid: Grid | None = None
    _cached: CertifiedResult | None = None
    _cached_revision: int | None = None
    _cached_model_digest: str | None = None
    _salvaged_witnesses: list = field(default_factory=list)
    _family: ForecastFamilyEnvelope | None = None
    _last_invalidate_kind: str = "init"
    _stale: bool = False
    _seed_expanded: list = field(default_factory=list)

    def __post_init__(self):
        grid = self.graph.grid
        self._baseline_grid = Grid(
            grid.start_s, grid.deadline_s, grid.step_s, grid.capacity_wh, grid.reserve_wh
        )
        self._family = ForecastFamilyEnvelope(grid.reserve_wh, grid.capacity_wh)
        self._family.observe_graph(self.graph)

    def _model_digest(self):
        return GraphReferenceModel(self.graph).digest()

    def apply_revision(self, batch: Batch) -> dict:
        """Apply a forecast/terminal batch via the public Graph API."""
        unsupported = check_supported_session(self.graph, self._baseline_grid)
        if unsupported:
            self.costs.unsupported += 1
            self._cached = None
            self._stale = True
            self._last_invalidate_kind = unsupported
            return {"kind": unsupported, "dirty": set()}

        revision_class = classify_batch(self.graph, batch)
        started = perf_counter_ns()
        dirty, n_arcs, n_terms = self.graph.apply(batch)
        self.costs.discovery_ms += _ms(started)

        if not dirty:
            self.costs.noop_revisions += 1
            self._last_invalidate_kind = "noop"
            return {"kind": "noop", "dirty": set(), "n_arc_edits": n_arcs, "n_terminal_edits": n_terms}

        return self.on_graph_revision(
            dirty, n_arcs=n_arcs, n_terms=n_terms, revision_class=revision_class
        )

    def _revalidate_witnesses(self, witnesses):
        salvaged = []
        seed = set()
        for wit in witnesses or []:
            self.costs.witness_revalidations += 1
            try:
                replay_arcs(self.graph, self.request.source, wit.threshold_wh, wit.arc_ids)
                state = self.request.source
                seed.add(state)
                for arc_id in wit.arc_ids:
                    movement = self.graph.outgoing[state].get(arc_id)
                    if movement is None:
                        raise ValueError("arc gone")
                    state = movement.arc.target
                    seed.add(state)
                if wit.site not in self.graph.terminals[state]:
                    raise ValueError("terminal lost")
                salvaged.append(wit)
                self.costs.witness_survivals += 1
            except Exception:  # noqa: BLE001
                self.costs.witness_failures += 1
        return salvaged, seed

    def on_graph_revision(self, dirty, *, n_arcs=0, n_terms=0, revision_class="mixed"):
        """Mark the session stale after the graph was already updated."""
        dirty = set(dirty)
        if not dirty:
            self.costs.noop_revisions += 1
            self._last_invalidate_kind = "noop"
            return {"kind": "noop", "dirty": set(), "n_arc_edits": n_arcs, "n_terminal_edits": n_terms}

        self.costs.nonempty_revisions += 1
        if revision_class == "worsening":
            self.costs.worsening_revisions += 1
        elif revision_class == "improving":
            self.costs.improving_revisions += 1
        else:
            revision_class = "mixed"
            self.costs.mixed_revisions += 1

        inv_started = perf_counter_ns()
        salvaged, wit_states = self._revalidate_witnesses(
            self._cached.witnesses if self._cached is not None else []
        )
        prev_expanded = []
        if self._cached is not None:
            prev_expanded = list(
                (self._cached.diagnostics or {}).get("expanded_state_ids") or []
            )

        if self._family is not None:
            if self._family.membership(self.graph):
                self.costs.envelope_membership_ok += 1
                membership = True
            else:
                self.costs.envelope_membership_fail += 1
                membership = False
                self._family.observe_graph(self.graph)
        else:
            membership = False

        seed = set(prev_expanded) | set(wit_states) | set(dirty)
        self._seed_expanded = sorted(seed)
        self._salvaged_witnesses = salvaged
        self._stale = True
        # Keep the previous result only as a seed source; identity is stale.
        self._cached_revision = None
        self._cached_model_digest = None
        if not self.reuse:
            self._cached = None
            self._seed_expanded = []
            self.costs.full_clears += 1
        self.costs.invalidate_ms += _ms(inv_started)
        self._last_invalidate_kind = revision_class
        return {
            "kind": revision_class,
            "dirty": dirty,
            "n_arc_edits": n_arcs,
            "n_terminal_edits": n_terms,
            "salvaged_witnesses": len(salvaged),
            "envelope_membership": membership,
            "reuse_enabled": self.reuse,
            "seed_expanded": len(self._seed_expanded),
        }

    def certify(self) -> CertifiedResult:
        """Return a certificate for the current revision (refine if needed)."""
        unsupported = check_supported_session(self.graph, self._baseline_grid)
        if unsupported:
            self.costs.unsupported += 1
            raise RuntimeError(unsupported)

        digest = self._model_digest()
        if (
            self.reuse
            and not self._stale
            and self._cached is not None
            and self._cached_revision == self.graph.revision
            and self._cached_model_digest == digest
        ):
            return self._cached

        started = perf_counter_ns()
        seeded = bool(self.reuse and self._seed_expanded)
        if self.reuse and self._seed_expanded:
            self.costs.seeded_refines += 1
            result = solve_model(
                GraphReferenceModel(self.graph),
                self.request,
                seed_expanded=self._seed_expanded,
            )
        else:
            self.costs.unseeded_solves += 1
            if not self.reuse:
                self.costs.full_clears += 1
            result = solve(self.graph, self.request)
        self.costs.refine_ms += _ms(started)
        self._cached = result
        self._cached_revision = self.graph.revision
        self._cached_model_digest = digest
        self._stale = False
        self._seed_expanded = list(
            (result.diagnostics or {}).get("expanded_state_ids") or []
        )
        result.diagnostics = dict(result.diagnostics or {})
        result.diagnostics["dynamic"] = {
            "reuse": self.reuse,
            "last_invalidate_kind": self._last_invalidate_kind,
            "seeded": seeded,
            "bound_tables_retained": False,
            "reuse_kind": "seed_expanded_fresh_bounds",
            "salvaged_witness_sites": [w.site for w in self._salvaged_witnesses],
            "costs": {
                "noop_revisions": self.costs.noop_revisions,
                "nonempty_revisions": self.costs.nonempty_revisions,
                "full_clears": self.costs.full_clears,
                "seeded_refines": self.costs.seeded_refines,
                "unseeded_solves": self.costs.unseeded_solves,
                "worsening_revisions": self.costs.worsening_revisions,
                "improving_revisions": self.costs.improving_revisions,
                "mixed_revisions": self.costs.mixed_revisions,
                "witness_revalidations": self.costs.witness_revalidations,
                "witness_survivals": self.costs.witness_survivals,
                "witness_failures": self.costs.witness_failures,
                "envelope_membership_ok": self.costs.envelope_membership_ok,
                "envelope_membership_fail": self.costs.envelope_membership_fail,
                "invalidate_ms": round(self.costs.invalidate_ms, 6),
                "refine_ms": round(self.costs.refine_ms, 6),
                "discovery_ms": round(self.costs.discovery_ms, 6),
            },
        }
        return result

    def certify_static_ablation(self) -> CertifiedResult:
        """Fresh static solve with no session reuse (isolates dynamic benefit)."""
        return solve(self.graph, self.request)
