"""Certificate-preserving dynamic maintenance (STEP 10 / G3a).

Under Gate G2 ``ITERATE`` this module prioritizes **soundness**: nonempty
revisions invalidate cached exactness, optionally salvage upper witnesses by
independent replay, and re-refine. ``reuse=False`` forces a static rebuild
ablation. No performance claims.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.certified.contracts import CertifiedRequest, CertifiedResult, SolveMode
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.resource_envelopes import (
    inverse_feasible,
    optimistic_inverse_envelope,
)
from dart_ev.certified.solver import solve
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
            # Dominated: for all q in [r,C], env(q) <= inv(q) when inv finite.
            for q in range(self.reserve, self.capacity + 1):
                fa = inv.requirement(q)
                if fa is None:
                    continue
                lo = self.envelope.requirement(q)
                if lo is None or lo > fa:
                    return False
        return True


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
        """Apply a forecast/terminal batch; invalidate caches conservatively."""
        unsupported = check_supported_session(self.graph, self._baseline_grid)
        if unsupported:
            self.costs.unsupported += 1
            self._cached = None
            self._last_invalidate_kind = unsupported
            return {"kind": unsupported, "dirty": set()}

        started = perf_counter_ns()
        dirty, n_arcs, n_terms = self.graph.apply(batch)
        self.costs.discovery_ms += _ms(started)

        if not dirty:
            self.costs.noop_revisions += 1
            self._last_invalidate_kind = "noop"
            return {"kind": "noop", "dirty": set(), "n_arc_edits": n_arcs, "n_terminal_edits": n_terms}

        meta = self.on_graph_revision(dirty, n_arcs=n_arcs, n_terms=n_terms)
        return meta

    def on_graph_revision(self, dirty, *, n_arcs=0, n_terms=0):
        """Invalidate after the graph was already updated (shared-graph fair pilots)."""
        dirty = set(dirty)
        if not dirty:
            self.costs.noop_revisions += 1
            self._last_invalidate_kind = "noop"
            return {"kind": "noop", "dirty": set(), "n_arc_edits": n_arcs, "n_terminal_edits": n_terms}

        self.costs.nonempty_revisions += 1
        inv_started = perf_counter_ns()
        salvaged = []
        if self._cached is not None:
            for wit in self._cached.witnesses:
                self.costs.witness_revalidations += 1
                try:
                    replay_arcs(self.graph, self.request.source, wit.threshold_wh, wit.arc_ids)
                    # Terminal still eligible?
                    # replay_arcs does not check site; check terminals at end state
                    # by replaying path endpoints via witness terminal_state if still valid
                    state = self.request.source
                    ok = True
                    for arc_id in wit.arc_ids:
                        movement = self.graph.outgoing[state].get(arc_id)
                        if movement is None:
                            ok = False
                            break
                        state = movement.arc.target
                    if not ok or wit.site not in self.graph.terminals[state]:
                        raise ValueError("terminal lost")
                    salvaged.append(wit)
                    self.costs.witness_survivals += 1
                except Exception:  # noqa: BLE001
                    self.costs.witness_failures += 1

        # Envelope membership (10C): unknown/fail → note; always invalidate cached result.
        if self._family is not None:
            if self._family.membership(self.graph):
                self.costs.envelope_membership_ok += 1
                membership = True
            else:
                self.costs.envelope_membership_fail += 1
                membership = False
                # Refresh family to the new snapshot for future checks
                self._family.observe_graph(self.graph)
        else:
            membership = False

        # Conservative: drop cached certificate (never reuse EXACT status).
        self._cached = None
        self._cached_revision = None
        self._cached_model_digest = None
        self._salvaged_witnesses = salvaged
        self.costs.full_clears += 1
        self.costs.invalidate_ms += _ms(inv_started)
        self._last_invalidate_kind = "mixed_invalidate"
        return {
            "kind": "mixed_invalidate",
            "dirty": dirty,
            "n_arc_edits": n_arcs,
            "n_terminal_edits": n_terms,
            "salvaged_witnesses": len(salvaged),
            "envelope_membership": membership,
            "reuse_enabled": self.reuse,
        }

    def certify(self) -> CertifiedResult:
        """Return a certificate for the current revision (refine if needed)."""
        unsupported = check_supported_session(self.graph, self._baseline_grid)
        if unsupported:
            self.costs.unsupported += 1
            # Emit an honest unsupported-like unresolved result via fresh solve after reset
            # Callers should treat apply_revision UNSUPPORTED as authoritative.
            raise RuntimeError(unsupported)

        digest = self._model_digest()
        if (
            self.reuse
            and self._cached is not None
            and self._cached_revision == self.graph.revision
            and self._cached_model_digest == digest
        ):
            return self._cached

        started = perf_counter_ns()
        # Static-without-reuse ablation: always fresh solve on current graph.
        result = solve(self.graph, self.request)
        self.costs.refine_ms += _ms(started)
        self._cached = result
        self._cached_revision = self.graph.revision
        self._cached_model_digest = digest
        # Attach salvage diagnostics (informational; bounds come from fresh refine)
        result.diagnostics = dict(result.diagnostics or {})
        result.diagnostics["dynamic"] = {
            "reuse": self.reuse,
            "last_invalidate_kind": self._last_invalidate_kind,
            "salvaged_witness_sites": [w.site for w in self._salvaged_witnesses],
            "costs": {
                "noop_revisions": self.costs.noop_revisions,
                "nonempty_revisions": self.costs.nonempty_revisions,
                "full_clears": self.costs.full_clears,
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
