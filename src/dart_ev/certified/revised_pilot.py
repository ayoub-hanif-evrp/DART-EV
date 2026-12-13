"""STEP 14R-G revised scientific pilots (Gates G2 / G3 / G4 reevaluation).

Equal-service timing under dart-ev-timing-v2. Historical static/dynamic pilot
deposits are not rewritten.
"""

from __future__ import annotations

import json
import random
import tracemalloc
from pathlib import Path
from time import perf_counter_ns

import yaml

from dart_ev.certified import (
    BOUND_BASELINE,
    BOUND_SITE_TIME,
    VERIFICATION_EVIDENCE,
    CertifiedRequest,
    SolveMode,
    build_certificate,
    check_certificate,
    check_certificate_model,
    solve_model,
)
from dart_ev.certified.dynamic_repair import DynamicCertifiedSession
from dart_ev.certified.frontier_policy import POLICY_CERTIFICATE, POLICY_CHRONOLOGICAL
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.refinement import MAINT_FULL, MAINT_INCREMENTAL
from dart_ev.certified.static_pilot import (
    make_synthetic_graph,
    oracle_validate_exact_thresholds,
)
from dart_ev.certified.timing_contract import conventional_median, empty_timing_row, ms_since
from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache
from dart_ev.incremental import Arc, Batch, Index
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.incremental.reference import full_direct
from dart_ev.networks.casablanca_local import (
    load_topology,
    neighborhood,
    resolve_casablanca_network_json,
)
from dart_ev.networks.synthetic_external import build_synthetic_external_graph


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "configs" / "cert_revised_pilot_v2.yaml"
OUT_DIR = ROOT / "results" / "v2" / "revised_pilot"

CERT_METHOD_SPECS = {
    "cert-chrono-full": {
        "bound_maintenance": MAINT_FULL,
        "frontier_policy": POLICY_CHRONOLOGICAL,
        "bound_policy": BOUND_BASELINE,
    },
    "cert-chrono-incr": {
        "bound_maintenance": MAINT_INCREMENTAL,
        "frontier_policy": POLICY_CHRONOLOGICAL,
        "bound_policy": BOUND_BASELINE,
    },
    "cert-certdir-incr": {
        "bound_maintenance": MAINT_INCREMENTAL,
        "frontier_policy": POLICY_CERTIFICATE,
        "bound_policy": BOUND_BASELINE,
    },
    "cert-site_time-incr": {
        "bound_maintenance": MAINT_INCREMENTAL,
        "frontier_policy": POLICY_CHRONOLOGICAL,
        "bound_policy": BOUND_SITE_TIME,
    },
    "cert-implicit-chrono-incr": {
        "bound_maintenance": MAINT_INCREMENTAL,
        "frontier_policy": POLICY_CHRONOLOGICAL,
        "bound_policy": BOUND_BASELINE,
        "implicit": True,
    },
    "cert-implicit-certdir-incr": {
        "bound_maintenance": MAINT_INCREMENTAL,
        "frontier_policy": POLICY_CERTIFICATE,
        "bound_policy": BOUND_BASELINE,
        "implicit": True,
    },
}


def load_config(path=None):
    path = Path(path or DEFAULT_CONFIG)
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    cfg["_config_path"] = str(path)
    return cfg


def _gap(lo, up):
    if lo is None or up is None:
        return None
    return up - lo


def _build_request(mode_spec, k, source, capacity, reserve, max_expansions=None, policy=BOUND_BASELINE):
    mode = mode_spec["mode"]
    if mode == "exact":
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.EXACT,
            bound_policy=policy, max_expansions=max_expansions,
        )
    if mode == "tolerance":
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.TOLERANCE,
            epsilon_ticks=int(mode_spec["epsilon_ticks"]),
            bound_policy=policy, max_expansions=max_expansions,
        )
    if mode == "known_charge":
        frac = float(mode_spec.get("battery_frac", 0.5))
        span = capacity - reserve
        battery = reserve + int(round(frac * span))
        battery = min(capacity, max(reserve, battery))
        return CertifiedRequest(
            source=source, k=k, mode=SolveMode.KNOWN_CHARGE,
            starting_charge=battery, j=int(mode_spec.get("j", 1)),
            bound_policy=policy, max_expansions=max_expansions,
        )
    raise ValueError(mode)


def _valid_sources(graph, requested):
    out = []
    for s in requested:
        s = int(s)
        if 0 <= s < len(graph.states):
            out.append(s)
    return out or [0]


def _rank_values(graph, source, k):
    direct = full_direct(graph)[source]
    vals = sorted(direct.values())[:k]
    while len(vals) < k:
        vals.append(None)
    return vals, direct


def run_index(graph, source, k):
    timing = empty_timing_row()
    tracemalloc.start()
    t0 = perf_counter_ns()
    idx = Index(graph, k, all_sites=False)
    timing["method_prep_ms"] = ms_since(t0)
    t1 = perf_counter_ns()
    labels = idx.labels(source)
    timing["query_ms"] = ms_since(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    timing["total_solver_ms"] = timing["method_prep_ms"] + timing["query_ms"]
    timing["total_service_ms"] = timing["total_solver_ms"]
    rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
    return {
        "method": "index-topk",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        **timing,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(graph.states),
        "n_movements": len(graph.arcs),
        "thresholds": rows,
        "expanded_states": len(graph.states),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_demand(graph, source, k):
    timing = empty_timing_row()
    tracemalloc.start()
    t0 = perf_counter_ns()
    dem = DemandDrivenBackward(graph, k)
    timing["method_prep_ms"] = ms_since(t0)
    t1 = perf_counter_ns()
    labels = dem.labels(source)
    timing["query_ms"] = ms_since(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    timing["total_solver_ms"] = timing["method_prep_ms"] + timing["query_ms"]
    timing["total_service_ms"] = timing["total_solver_ms"]
    rows = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in labels]
    return {
        "method": "demand-driven",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        **timing,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(dem.rows),
        "n_movements": sum(len(graph.outgoing[s]) for s in dem.rows),
        "thresholds": rows,
        "expanded_states": len(dem.rows),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_forward(graph, source, k):
    timing = empty_timing_row()
    tracemalloc.start()
    t0 = perf_counter_ns()
    fwd = ForwardModel(graph)
    timing["method_prep_ms"] = ms_since(t0)
    t1 = perf_counter_ns()
    ranked = fwd.rank_thresholds(source, k, witnesses=False)
    timing["query_ms"] = ms_since(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    timing["total_solver_ms"] = timing["method_prep_ms"] + timing["query_ms"]
    timing["total_service_ms"] = timing["total_solver_ms"]
    rows = [{"site": r["site"], "threshold_wh": r["threshold_wh"]} for r in ranked]
    return {
        "method": "forward",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        **timing,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(graph.states),
        "n_movements": len(graph.arcs),
        "thresholds": rows,
        "expanded_states": len(graph.states),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_selective(graph, source, k):
    timing = empty_timing_row()
    tracemalloc.start()
    t0 = perf_counter_ns()
    cache = SelectiveDemandCache(graph, k)
    timing["method_prep_ms"] = ms_since(t0)
    t1 = perf_counter_ns()
    ranked = cache.thresholds(source)
    timing["query_ms"] = ms_since(t1)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    timing["total_solver_ms"] = timing["method_prep_ms"] + timing["query_ms"]
    timing["total_service_ms"] = timing["total_solver_ms"]
    rows = [{"site": site, "threshold_wh": val} for val, site in ranked]
    return {
        "method": "selective-demand",
        "status": "ok" if len(rows) >= k else "insufficient_sites",
        **timing,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": len(cache.rows),
        "n_movements": len(graph.arcs),
        "thresholds": rows,
        "expanded_states": len(cache.rows),
        "frontier_states": 0,
        "initial_gap": None,
        "final_gap": 0 if rows else None,
    }


def run_certified(graph, request, method_name):
    spec = CERT_METHOD_SPECS[method_name]
    timing = empty_timing_row()
    tracemalloc.start()
    t0 = perf_counter_ns()
    result = solve_model(
        GraphReferenceModel(graph),
        request,
        bound_maintenance=spec["bound_maintenance"],
        frontier_policy=spec["frontier_policy"],
    )
    timing["query_ms"] = ms_since(t0)
    t1 = perf_counter_ns()
    cert = build_certificate(graph, request, result)
    timing["cert_serialize_ms"] = ms_since(t1)
    t2 = perf_counter_ns()
    report = check_certificate(graph, cert, verification=VERIFICATION_EVIDENCE)
    timing["checker_ms"] = ms_since(t2)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    timing["total_solver_ms"] = timing["query_ms"]
    timing["total_service_ms"] = (
        timing["query_ms"] + timing["cert_serialize_ms"] + timing["checker_ms"]
    )
    hist = result.diagnostics.get("history") or []
    first = hist[0] if hist else {}
    initial_gap = None
    final_gap = None
    if first:
        initial_gap = _gap(
            (first.get("fresh_L_ranks") or [None])[0],
            (first.get("fresh_U_ranks") or [None])[0],
        )
    if result.ranks:
        final_gap = _gap(result.ranks[0].lower, result.ranks[0].upper)
    return {
        "method": method_name,
        "status": result.status,
        **timing,
        "peak_tracemalloc_bytes": peak,
        "n_states_materialized": result.expanded_states,
        "n_movements": result.generated_movements,
        "expanded_states": result.expanded_states,
        "frontier_states": result.frontier_states,
        "iterations": result.iterations,
        "stop_reason": result.stop_reason,
        "initial_gap": initial_gap,
        "final_gap": final_gap,
        "thresholds": [
            {
                "site": None,
                "threshold_wh": r.lower if r.exact else None,
                "L": r.lower,
                "U": r.upper,
            }
            for r in result.ranks
        ],
        "bound_policy": request.bound_policy,
        "bound_maintenance": spec["bound_maintenance"],
        "frontier_policy": spec["frontier_policy"],
        "checker_accepted": report.accepted,
        "checker_errors": list(report.errors),
        "unresolved": result.status in {"UNRESOLVED", "RESOURCE_LIMIT"},
    }


BASELINE_RUNNERS = {
    "index-topk": run_index,
    "demand-driven": run_demand,
    "forward": run_forward,
    "selective-demand": run_selective,
}


def _annotate_static(out, *, panel, seed, source, k, mode_spec, graph, graph_build_ms,
                     R_vals, direct, max_exp=None):
    n_states = len(graph.states)
    oracle_ok = True
    oracle_ms = 0.0
    status = out.get("status")
    # Oracle exact-threshold match only when the method claims a complete exact answer.
    claims_exact = mode_spec["mode"] == "exact" and status in {
        "ok", "EXACT", "INSUFFICIENT_SITES",
    }
    if claims_exact:
        t_or = perf_counter_ns()
        oracle_ok = oracle_validate_exact_thresholds(
            graph, source, k, out.get("thresholds") or [],
        )
        oracle_ms = ms_since(t_or)
    elif mode_spec["mode"] == "exact" and status in {"RESOURCE_LIMIT", "UNRESOLVED"}:
        # Capped / incomplete probes: evidence checker is the validity gate.
        oracle_ok = True
        oracle_ms = 0.0
    out["oracle_validation_ms"] = oracle_ms
    out["oracle_exact_compared"] = bool(claims_exact)
    out.update({
        "panel": panel,
        "seed": seed,
        "source": source,
        "k": k,
        "mode_id": mode_spec["id"],
        "mode": mode_spec["mode"],
        "epsilon_ticks": mode_spec.get("epsilon_ticks"),
        "graph_build_ms": graph_build_ms,
        "n_states_ref": n_states,
        "n_arcs_ref": len(graph.arcs),
        "materialized_fraction": (
            out["expanded_states"] / n_states if n_states else None
        ),
        "R_star_rank1": R_vals[0] if R_vals else None,
        "n_sites_reachable": len(direct),
        "max_expansions": max_exp,
        "validity_ok": bool(out.get("checker_accepted", True)) and oracle_ok,
    })
    return out


def run_static_panel(cfg, panel_key):
    panel = cfg["panels"][panel_key]
    if not panel.get("enabled", True):
        return []
    rows = []
    gcfg = panel["graph"]
    caps = panel.get("resource_caps", {}).get("cert_max_expansions", [None])
    methods = list(panel["methods"])
    for seed in panel["seeds"]:
        t_build = perf_counter_ns()
        graph = make_synthetic_graph(
            seed,
            layers_choices=gcfg["layers"],
            width_choices=gcfg["width"],
            capacity_choices=gcfg["capacity_choices"],
            reserve_max=gcfg["reserve_max"],
        )
        graph_build_ms = ms_since(t_build)
        sources = _valid_sources(graph, panel.get("sources") or [0])
        for source in sources:
            for k in panel["k_values"]:
                t_ref = perf_counter_ns()
                R_vals, direct = _rank_values(graph, source, k)
                ref_ms = ms_since(t_ref)
                for mode_spec in panel["modes"]:
                    if mode_spec["mode"] == "exact":
                        for name in methods:
                            runner = BASELINE_RUNNERS.get(name)
                            if runner is None:
                                continue
                            out = runner(graph, source, k)
                            out = _annotate_static(
                                out, panel=panel_key, seed=seed, source=source, k=k,
                                mode_spec=mode_spec, graph=graph,
                                graph_build_ms=graph_build_ms,
                                R_vals=R_vals, direct=direct,
                            )
                            out["reference_ms_outside"] = ref_ms
                            rows.append(out)
                    for name in methods:
                        if name not in CERT_METHOD_SPECS or CERT_METHOD_SPECS[name].get("implicit"):
                            continue
                        policy = CERT_METHOD_SPECS[name]["bound_policy"]
                        for max_exp in caps:
                            req = _build_request(
                                mode_spec, k, source,
                                graph.grid.capacity_wh, graph.grid.reserve_wh,
                                max_expansions=max_exp, policy=policy,
                            )
                            out = run_certified(graph, req, name)
                            out = _annotate_static(
                                out, panel=panel_key, seed=seed, source=source, k=k,
                                mode_spec=mode_spec, graph=graph,
                                graph_build_ms=graph_build_ms,
                                R_vals=R_vals, direct=direct, max_exp=max_exp,
                            )
                            out["reference_ms_outside"] = ref_ms
                            rows.append(out)
    return rows


def _make_edit(rng, graph, kind, next_id):
    existing = list(graph.arcs)
    n_arcs = max(1, len(existing))
    if kind == "upsert_samples" and existing:
        arc_id = rng.choice(existing)
        old = graph.arcs[arc_id].arc
        samples = tuple(rng.randint(-6, 9) for _ in range(rng.randint(1, 3)))
        batch = Batch(upsert=(Arc(old.id, old.source, old.target, samples),))
        return batch, {"kind": kind, "changed_arcs": 1, "n_arcs_before": n_arcs}
    if kind == "delete_restore" and existing:
        arc_id = rng.choice(existing)
        old = graph.arcs[arc_id].arc
        return Batch(delete=(arc_id,)), {
            "kind": kind, "phase": "delete", "restore": old,
            "changed_arcs": 1, "n_arcs_before": n_arcs,
        }
    if kind == "terminal_toggle":
        state = rng.randrange(len(graph.states))
        site = rng.randint(0, 5)
        enabled = site not in graph.terminals[state]
        batch = Batch(terminals=((state, site, enabled),))
        return batch, {"kind": kind, "changed_arcs": 0, "n_arcs_before": n_arcs}
    states = graph.states
    allowed = [
        (i, j) for i in range(len(states)) for j in range(len(states))
        if states[i][1] < states[j][1]
    ]
    if not allowed:
        return Batch(), {"kind": "noop", "changed_arcs": 0, "n_arcs_before": n_arcs}
    src, tgt = rng.choice(allowed)
    batch = Batch(upsert=(Arc(next_id, src, tgt, (rng.randint(-4, 8),)),))
    return batch, {"kind": "mixed", "changed_arcs": 1, "n_arcs_before": n_arcs, "next_id": next_id + 1}


class _LifecycleDriver:
    """Equal-service lifecycle driver with implemented origin diversification.

    14R-H1 accounting:
    * Timed query records threshold rows; oracle validates those rows only
      (never re-enters the measured method).
    * Certificate serialize + evidence checker are timed separately for cert methods.
    """

    def __init__(self, name, graph, k, primary_source, alt_sources):
        self.name = name
        self.graph = graph
        self.k = k
        self.primary_source = primary_source
        self.alt_sources = list(alt_sources) or [primary_source]
        self.B = 0.0
        self.Q = []  # solver-only query batch totals
        self.Q_serialize = []
        self.Q_checker = []
        self.U = []
        self.validity_ok = True
        self.prefix_totals = []
        self.prefix_totals_certified_service = []
        self.origin_trace = []
        self._index = None
        self._demand = None
        self._selective = None
        self._snapshot = None
        self._session = None
        self._last_result = None
        self._last_request = None
        self._cold()

    def _cold(self):
        t0 = perf_counter_ns()
        if self.name == "index-topk":
            self._index = Index(self.graph, self.k)
        elif self.name == "demand-driven":
            self._demand = DemandDrivenBackward(self.graph, self.k)
        elif self.name == "selective-demand":
            self._selective = SelectiveDemandCache(self.graph, self.k)
        elif self.name == "snapshot-cache":
            self._snapshot = BoundedSnapshotCache(max_entries=32)
        elif self.name == "cert-static":
            req = CertifiedRequest(
                source=self.primary_source, k=self.k, mode=SolveMode.EXACT,
            )
            self._session = DynamicCertifiedSession(self.graph, req, reuse=False)
            self._last_request = req
        elif self.name == "cert-dynamic":
            req = CertifiedRequest(
                source=self.primary_source, k=self.k, mode=SolveMode.EXACT,
            )
            self._session = DynamicCertifiedSession(self.graph, req, reuse=True)
            self._last_request = req
        else:
            raise ValueError(self.name)
        self.B = ms_since(t0)

    def _pick_sources(self, n_queries, repeat_frac):
        """First half (by repeat_frac) stay on primary; rest alternate origins."""
        n_repeat = max(0, int(round(n_queries * float(repeat_frac))))
        sources = []
        for i in range(n_queries):
            if i < n_repeat:
                sources.append(self.primary_source)
            else:
                alt = self.alt_sources[i % len(self.alt_sources)]
                sources.append(alt)
        return sources

    def query_batch(self, n_queries, repeat_frac):
        sources = self._pick_sources(n_queries, repeat_frac)
        self.origin_trace.append(list(sources))
        recorded = []  # (src, threshold_rows)
        t0 = perf_counter_ns()
        last_rows = None
        last_result = None
        last_req = None
        for src in sources:
            rows, result, req = self._query_one(src)
            recorded.append((src, rows))
            last_rows = rows
            if result is not None:
                last_result = result
                last_req = req
        query_ms = ms_since(t0)
        self.Q.append(query_ms)

        serialize_ms = 0.0
        checker_ms = 0.0
        if self.name in {"cert-static", "cert-dynamic"} and last_result is not None:
            t1 = perf_counter_ns()
            cert = build_certificate(self.graph, last_req, last_result)
            serialize_ms = ms_since(t1)
            t2 = perf_counter_ns()
            report = check_certificate(
                self.graph, cert, verification=VERIFICATION_EVIDENCE,
            )
            checker_ms = ms_since(t2)
            if not report.accepted:
                self.validity_ok = False
        self.Q_serialize.append(serialize_ms)
        self.Q_checker.append(checker_ms)

        # Oracle outside timers — validate *recorded* outputs only (H1.3).
        t_or = perf_counter_ns()
        for src, rows in recorded:
            if not oracle_validate_exact_thresholds(self.graph, src, self.k, rows):
                self.validity_ok = False
        self._last_oracle_ms = ms_since(t_or)
        self._last_result = last_result
        self._last_request = last_req
        return last_rows

    def _query_one(self, src):
        """Return (threshold_rows, optional CertifiedResult, optional request)."""
        if self.name == "index-topk":
            labels = self._index.labels(src)
            return [{"threshold_wh": lab.need_wh} for lab in labels], None, None
        if self.name == "demand-driven":
            return (
                [{"threshold_wh": v} for v, _ in self._demand.thresholds(src)],
                None,
                None,
            )
        if self.name == "selective-demand":
            return (
                [{"threshold_wh": v} for v, _ in self._selective.thresholds(src)],
                None,
                None,
            )
        if self.name == "snapshot-cache":
            rows, _ = self._snapshot.query_thresholds(self.graph, src, self.k)
            return [{"threshold_wh": r["threshold_wh"]} for r in rows], None, None
        if self.name in {"cert-static", "cert-dynamic"}:
            if src == self.primary_source:
                result = self._session.certify()
                req = self._session.request
            else:
                req = CertifiedRequest(source=src, k=self.k, mode=SolveMode.EXACT)
                result = solve_model(GraphReferenceModel(self.graph), req)
            rows = [
                {
                    "threshold_wh": r.lower if r.exact else None,
                    "L": r.lower,
                    "U": r.upper,
                }
                for r in result.ranks
            ]
            return rows, result, req
        raise ValueError(self.name)

    def update(self, batch, meta):
        t0 = perf_counter_ns()
        if self.name == "index-topk":
            from dart_ev.comparators.harness import _repair_index_after_external
            dirty = meta.get("dirty") or set()
            _repair_index_after_external(self._index, dirty)
        elif self.name == "demand-driven":
            pass
        elif self.name == "selective-demand":
            self._selective.observe_apply(meta.get("dirty") or set(), batch)
        elif self.name == "snapshot-cache":
            pass
        elif self.name in {"cert-static", "cert-dynamic"}:
            self._session.on_graph_revision(
                meta.get("dirty") or set(),
                n_arcs=meta.get("n_arc_edits", 0),
                n_terms=meta.get("n_terminal_edits", 0),
            )
        self.U.append(ms_since(t0))

    def cumulative(self):
        """Solver-only lifecycle: B + Q + U (certificate work excluded)."""
        total = self.B
        prefixes = []
        if self.Q:
            total += self.Q[0]
            prefixes.append(total)
        for j in range(len(self.U)):
            total += self.U[j]
            if j + 1 < len(self.Q):
                total += self.Q[j + 1]
            prefixes.append(total)
        self.prefix_totals = prefixes
        return total

    def cumulative_certified_service(self):
        """B + (Q + serialize + checker) + U for cert methods; else == cumulative()."""
        total = self.B
        prefixes = []
        if self.Q:
            total += self.Q[0] + self.Q_serialize[0] + self.Q_checker[0]
            prefixes.append(total)
        for j in range(len(self.U)):
            total += self.U[j]
            if j + 1 < len(self.Q):
                total += (
                    self.Q[j + 1]
                    + self.Q_serialize[j + 1]
                    + self.Q_checker[j + 1]
                )
            prefixes.append(total)
        self.prefix_totals_certified_service = prefixes
        return total


def run_dynamic_panel(cfg):
    panel = cfg["panels"]["C_dynamic_lifecycle"]
    if not panel.get("enabled", True):
        return []
    rows = []
    kinds = panel["edit_kinds"]
    primary = int(panel["source"])
    for seed in panel["seeds"]:
        for m_revs in panel["revision_counts"]:
            t_build = perf_counter_ns()
            graph = make_synthetic_graph(
                seed,
                layers_choices=panel["graph"]["layers"],
                width_choices=panel["graph"]["width"],
                capacity_choices=panel["graph"]["capacity_choices"],
                reserve_max=panel["graph"]["reserve_max"],
            )
            graph_build_ms = ms_since(t_build)
            alt = [s for s in range(min(3, len(graph.states))) if s != primary]
            next_id = max(graph.arcs, default=-1) + 1
            rng = random.Random(seed * 1000 + m_revs)
            drivers = {
                name: _LifecycleDriver(name, graph, panel["k"], primary, alt)
                for name in panel["methods"]
            }
            for d in drivers.values():
                d.query_batch(panel["queries_per_revision"], panel["repeated_query_fraction"])

            pending_restore = None
            for j in range(m_revs):
                if pending_restore is not None:
                    batch = Batch(upsert=(pending_restore,))
                    meta = {
                        "kind": "delete_restore", "phase": "restore",
                        "changed_arcs": 1, "n_arcs_before": len(graph.arcs),
                    }
                    pending_restore = None
                else:
                    kind = kinds[j % len(kinds)]
                    batch, meta = _make_edit(rng, graph, kind, next_id)
                    if meta.get("next_id"):
                        next_id = meta["next_id"]
                    if meta.get("restore") is not None and meta.get("phase") == "delete":
                        pending_restore = meta["restore"]

                dirty, n_arc_edits, n_term_edits = graph.apply(batch)
                changed_frac = (meta.get("changed_arcs") or 0) / max(1, meta.get("n_arcs_before") or 1)
                meta_u = {
                    "dirty": dirty,
                    "changed_arc_fraction": changed_frac,
                    "affected_state_fraction": len(dirty) / max(1, len(graph.states)),
                    "n_arc_edits": n_arc_edits,
                    "n_terminal_edits": n_term_edits,
                    "edit_kind": meta.get("kind"),
                }
                for d in drivers.values():
                    d.update(batch, meta_u)
                    d.query_batch(
                        panel["queries_per_revision"],
                        panel["repeated_query_fraction"],
                    )

            for name, d in drivers.items():
                total_solver = d.cumulative()
                total_service = d.cumulative_certified_service()
                rows.append({
                    "panel": "C_dynamic_lifecycle",
                    "seed": seed,
                    "revisions": m_revs,
                    "method": name,
                    "graph_build_ms": graph_build_ms,
                    "B_ms": d.B,
                    "Q_ms": list(d.Q),
                    "Q_serialize_ms": list(d.Q_serialize),
                    "Q_checker_ms": list(d.Q_checker),
                    "U_ms": list(d.U),
                    "T_ms": total_solver,
                    "T_solver_only_ms": total_solver,
                    "T_certified_service_ms": total_service,
                    "prefix_T_ms": list(d.prefix_totals),
                    "prefix_T_certified_service_ms": list(d.prefix_totals_certified_service),
                    "validity_ok": d.validity_ok,
                    "k": panel["k"],
                    "primary_source": primary,
                    "origin_trace": d.origin_trace,
                    "n_states": len(graph.states),
                    "n_arcs": len(graph.arcs),
                    "repeated_query_fraction": panel["repeated_query_fraction"],
                    "timing_contract": "dart-ev-timing-v2-h1",
                    "oracle_used_recorded_output": True,
                })
    return rows


def run_external_panel(cfg):
    panel = cfg["panels"]["D_external_synthetic"]
    if not panel.get("enabled", True):
        return []
    rows = []
    t_build = perf_counter_ns()
    graph, meta = build_synthetic_external_graph()
    graph_build_ms = ms_since(t_build)
    for source in panel.get("sources") or [0]:
        source = int(source)
        for k in panel["k_values"]:
            R_vals, direct = _rank_values(graph, source, k)
            for mode_spec in panel["modes"]:
                for name in panel["methods"]:
                    if name in BASELINE_RUNNERS:
                        out = BASELINE_RUNNERS[name](graph, source, k)
                    elif name in CERT_METHOD_SPECS:
                        req = _build_request(
                            mode_spec, k, source,
                            graph.grid.capacity_wh, graph.grid.reserve_wh,
                            policy=CERT_METHOD_SPECS[name]["bound_policy"],
                        )
                        out = run_certified(graph, req, name)
                    else:
                        continue
                    out = _annotate_static(
                        out, panel="D_external_synthetic", seed=meta.get("network_id"),
                        source=source, k=k, mode_spec=mode_spec, graph=graph,
                        graph_build_ms=graph_build_ms, R_vals=R_vals, direct=direct,
                    )
                    out["network_class"] = meta.get("class", "SYNTHETIC_STRESS")
                    rows.append(out)
    return rows


def _build_casablanca_implicit(topology, root, depth, horizon):
    from dart_ev.certified.implicit_model import make_implicit_from_view
    from dart_ev.incremental import Grid
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import CostView, OnlineFootprint

    sub = neighborhood(topology, root, depth=depth)
    config = {
        "lag_s": 2, "bin_s": 2, "recent_window_s": 8, "recent_horizon_s": 2,
        "minimum_support": 1, "prior_strength": 1, "energy_ticks_per_wh": 1,
        "reserve_wh": 2, "distance_wh_per_m": 0.14,
    }
    vehicle = {
        "capacity_wh": 500, "mass_kg": 1500, "rotating_mass_kg": 32,
        "drag_coefficient": 0.3, "resistance_area_m2": 2, "rolling_coefficient": 0.01,
        "propulsion_efficiency": 0.9, "recuperation_efficiency": 0.7, "auxiliary_w": 800,
    }
    shape = {
        "boundary_mps": dict.fromkeys(sub["roads"], 6.0),
        "dwell_fraction": {},
        "insertion_s": {},
    }
    fit = {"traffic": {"rush": {}}, "motion": shape}
    field = Field(sub, config, vehicle, fit, [], "rush", 0)
    footprint = OnlineFootprint(sub)
    view = CostView(footprint, field, 1, horizon, "historical")
    grid = Grid(
        0, horizon, 1,
        round(vehicle["capacity_wh"] * config["energy_ticks_per_wh"]),
        int(config["reserve_wh"] * config["energy_ticks_per_wh"]),
    )
    model = make_implicit_from_view(view, [root], grid)
    source = model.state_id(("start:" + root, 0))
    return model, source, sub


def run_casablanca_panel(cfg):
    panel = cfg["panels"]["E_casablanca_neighborhood"]
    if not panel.get("enabled", True):
        return [], {"status": "disabled"}
    path = resolve_casablanca_network_json()
    if path is None:
        return [], {
            "status": "SKIPPED",
            "reason": "no local Casablanca network.json; no download performed",
        }
    topology = load_topology(path)
    # Prefer a known charging-edge root from 14R-F; else first station edge / origin.
    root = "1308568107"
    if root not in topology.get("roads", {}):
        stations = topology.get("stations") or []
        root = stations[0]["edge"] if stations else next(iter(topology["roads"]))
    rows = []
    depth = int(panel.get("depth", 1))
    horizon = int(panel.get("horizon_s", 30))
    for max_exp in panel.get("max_expansions", [None]):
        t_build = perf_counter_ns()
        model, source, sub = _build_casablanca_implicit(topology, root, depth, horizon)
        graph_build_ms = ms_since(t_build)
        for k in panel["k_values"]:
            for mode_spec in panel["modes"]:
                for name in panel["methods"]:
                    if name not in CERT_METHOD_SPECS:
                        continue
                    spec = CERT_METHOD_SPECS[name]
                    req = CertifiedRequest(
                        source=source, k=int(k), mode=SolveMode.EXACT,
                        max_expansions=max_exp,
                        bound_policy=spec["bound_policy"],
                    )
                    timing = empty_timing_row()
                    timing["graph_build_ms"] = graph_build_ms
                    tracemalloc.start()
                    t0 = perf_counter_ns()
                    result = solve_model(
                        model, req,
                        bound_maintenance=spec["bound_maintenance"],
                        frontier_policy=spec["frontier_policy"],
                    )
                    timing["query_ms"] = ms_since(t0)
                    t1 = perf_counter_ns()
                    cert = build_certificate(model, req, result)
                    timing["cert_serialize_ms"] = ms_since(t1)
                    t2 = perf_counter_ns()
                    report = check_certificate_model(
                        model, cert, verification=VERIFICATION_EVIDENCE,
                    )
                    timing["checker_ms"] = ms_since(t2)
                    peak = tracemalloc.get_traced_memory()[1]
                    tracemalloc.stop()
                    timing["total_solver_ms"] = timing["query_ms"]
                    timing["total_service_ms"] = (
                        timing["query_ms"]
                        + timing["cert_serialize_ms"]
                        + timing["checker_ms"]
                    )
                    gen = (result.diagnostics or {}).get("generation") or {}
                    rows.append({
                        "panel": "E_casablanca_neighborhood",
                        "method": name,
                        "status": result.status,
                        **timing,
                        "peak_tracemalloc_bytes": peak,
                        "checker_accepted": report.accepted,
                        "checker_errors": list(report.errors),
                        "validity_ok": report.accepted,
                        "k": k,
                        "mode_id": mode_spec["id"],
                        "mode": mode_spec["mode"],
                        "max_expansions": max_exp,
                        "root": root,
                        "depth": depth,
                        "horizon_s": horizon,
                        "n_roads_city": len(topology.get("roads", {})),
                        "n_roads_neighborhood": len(sub["roads"]),
                        "expanded_states": result.expanded_states,
                        "discovered_states": gen.get("n_states_discovered"),
                        "n_movements": result.generated_movements,
                        "ranks": [[r.lower, r.upper] for r in result.ranks],
                        "class": "CASABLANCA_NEIGHBORHOOD",
                        "note": "neighborhood_only_not_city_scale",
                        "network_path": str(path),
                    })
    meta = {
        "status": "RAN",
        "path": str(path),
        "root": root,
        "n_rows": len(rows),
        "disclosure": "Neighborhood smoke only; not city-scale reduction.",
    }
    return rows, meta


def _paired_ratios(rows, method_a, method_b, key="total_service_ms"):
    """Paired baseline/method ratios keyed by (panel, seed, source, k, mode_id, max_expansions)."""
    buckets = {}
    for r in rows:
        if r.get("method") not in {method_a, method_b}:
            continue
        if r.get("mode") not in (None, "exact"):
            if r.get("mode") != "exact":
                continue
        mk = (
            r.get("panel"), r.get("seed"), r.get("source"),
            r.get("k"), r.get("mode_id"), r.get("max_expansions"),
        )
        buckets.setdefault(mk, {})[r["method"]] = r.get(key)
    ratios = []
    for vals in buckets.values():
        a = vals.get(method_a)
        b = vals.get(method_b)
        if a is None or b is None or b == 0:
            continue
        ratios.append(a / b)
    return ratios


def summarize_g2(static_rows, casa_meta, cfg):
    median = conventional_median
    exact_uncapped = [
        r for r in static_rows
        if r.get("mode") == "exact" and r.get("max_expansions") is None
        and r.get("panel") in {"A_tiny_correctness", "B_medium_characterization"}
    ]
    cert_exact = [
        r for r in exact_uncapped
        if r["method"] in {"cert-chrono-incr", "cert-certdir-incr"}
    ]
    # Prefer chrono-incr as primary certified method for G2 comparison
    cert_primary = [r for r in exact_uncapped if r["method"] == "cert-chrono-incr"]
    index_exact = [r for r in exact_uncapped if r["method"] == "index-topk"]
    demand_exact = [r for r in exact_uncapped if r["method"] == "demand-driven"]

    validity_failures = [
        r for r in static_rows
        if r["method"].startswith("cert-") and r.get("validity_ok") is False
    ]
    # Status counts (do NOT alone prove early termination vs matched complete exact).
    early_known = [
        r for r in static_rows
        if r["method"].startswith("cert-") and r.get("mode") == "known_charge"
        and r.get("max_expansions") is None
        and r["status"] in {"CERTIFIED_FEASIBLE", "CERTIFIED_INSUFFICIENT"}
    ]
    early_tol = [
        r for r in static_rows
        if r["method"].startswith("cert-") and r.get("mode") == "tolerance"
        and r.get("max_expansions") is None
        and r["status"] == "TOLERANCE_MET"
    ]
    capped_success = [
        r for r in static_rows
        if r["method"].startswith("cert-")
        and r.get("max_expansions") is not None
        and r["status"] in {
            "EXACT", "INSUFFICIENT_SITES", "TOLERANCE_MET",
            "CERTIFIED_FEASIBLE", "CERTIFIED_INSUFFICIENT",
        }
        and r.get("n_states_ref")
        and r["expanded_states"] < r["n_states_ref"]
    ]
    # Matched complete exact expansion by (panel, seed, source, k, method).
    exact_uncapped_by_key = {}
    for r in static_rows:
        if (
            r.get("mode") == "exact"
            and r.get("max_expansions") is None
            and r["method"].startswith("cert-")
            and r.get("status") == "EXACT"
        ):
            key = (r.get("panel"), r.get("seed"), r.get("source"), r.get("k"), r["method"])
            exact_uncapped_by_key[key] = r.get("expanded_states")
    early_vs_matched = []
    for r in early_known + early_tol + capped_success:
        key = (r.get("panel"), r.get("seed"), r.get("source"), r.get("k"), r["method"])
        matched = exact_uncapped_by_key.get(key)
        if matched is None:
            # Fall back to same cell exact with cert-chrono-incr if method differs.
            key2 = (r.get("panel"), r.get("seed"), r.get("source"), r.get("k"), "cert-chrono-incr")
            matched = exact_uncapped_by_key.get(key2)
        if matched is not None and r.get("expanded_states") is not None:
            if r["expanded_states"] < matched:
                early_vs_matched.append(r)

    med_cert_frac = median([r["materialized_fraction"] for r in cert_primary])
    med_index_frac = median([r["materialized_fraction"] for r in index_exact])
    med_cert_mat = median([r["n_states_materialized"] for r in cert_primary])
    med_demand_mat = median([r["n_states_materialized"] for r in demand_exact])
    med_cert_svc = median([r["total_service_ms"] for r in cert_primary])
    med_cert_solver = median([r["total_solver_ms"] for r in cert_primary])
    med_index_svc = median([r["total_service_ms"] for r in index_exact])
    med_demand_svc = median([r["total_service_ms"] for r in demand_exact])
    med_checker = median([r.get("checker_ms", 0.0) for r in cert_primary])

    ratios_vs_demand = _paired_ratios(
        exact_uncapped, "demand-driven", "cert-chrono-incr", key="total_service_ms",
    )
    ratios_solver_vs_demand = _paired_ratios(
        exact_uncapped, "demand-driven", "cert-chrono-incr", key="total_solver_ms",
    )
    certdir_vs_chrono = _paired_ratios(
        exact_uncapped, "cert-chrono-incr", "cert-certdir-incr", key="total_solver_ms",
    )

    frac_improved = (
        med_cert_frac is not None and med_index_frac is not None
        and med_cert_frac < med_index_frac - 1e-9
    )
    less_than_demand = (
        med_cert_mat is not None and med_demand_mat is not None
        and med_cert_mat < med_demand_mat
    )
    service_faster_than_demand = (
        med_cert_svc is not None and med_demand_svc is not None
        and med_cert_svc < med_demand_svc
    )

    g2 = {
        "validity_mandatory": "PASS" if not validity_failures else "FAIL",
        "n_validity_failures": len(validity_failures),
        "median_materialized_fraction_cert_chrono_incr": med_cert_frac,
        "median_materialized_fraction_index": med_index_frac,
        "median_states_cert_chrono_incr": med_cert_mat,
        "median_states_demand": med_demand_mat,
        "median_total_service_ms_cert": med_cert_svc,
        "median_total_solver_ms_cert": med_cert_solver,
        "median_total_service_ms_index": med_index_svc,
        "median_total_service_ms_demand": med_demand_svc,
        "median_checker_ms": med_checker,
        "median_paired_ratio_demand_over_cert_service": median(ratios_vs_demand),
        "median_paired_ratio_demand_over_cert_solver": median(ratios_solver_vs_demand),
        "median_paired_ratio_chrono_over_certdir_solver": median(certdir_vs_chrono),
        "n_known_charge_certified": len(early_known),
        "n_tolerance_met": len(early_tol),
        "n_capped_early_decisions": len(capped_success),
        "n_early_vs_matched_exact_expansion": len(early_vs_matched),
        "early_decision_note": (
            "Status counts alone do not prove early termination; "
            "n_early_vs_matched_exact_expansion requires paired uncapped EXACT expansion."
        ),
        "n_cert_exact_rows": len(cert_exact),
        "fraction_improved_vs_index": frac_improved,
        "states_below_demand_median": less_than_demand,
        "service_faster_than_demand_median": service_faster_than_demand,
        "casablanca": casa_meta,
        "n_static_rows": len(static_rows),
        "config": cfg.get("name"),
        "timing_contract": "dart-ev-timing-v2",
    }

    if g2["validity_mandatory"] != "PASS":
        decision = "NO_GO"
        rationale = (
            "Validity failures under evidence checker / oracle — block certified "
            "performance claims until soundness is repaired."
        )
        redesign = "Fix checker/solver before any campaign."
    elif less_than_demand and service_faster_than_demand:
        decision = "GO_CONDITIONAL"
        rationale = (
            "After 14R repairs, exact certified chrono-incr shows both state and "
            "equal-service runtime benefit vs demand-driven on the revised synthetic "
            "panels. Still require confirmatory-v2 before top-tier performance claims; "
            "Casablanca remains neighborhood-only."
        )
        redesign = None
    elif len(early_known) + len(early_tol) + len(capped_success) > 0 and not (
        less_than_demand and service_faster_than_demand
    ):
        decision = "ITERATE"
        rationale = (
            "14R repairs preserve correctness and equal-service accounting, and "
            "known-charge / tolerance / capped probes still show early-decision value, "
            "but exact-mode certified refinement does not yet demonstrate a clear "
            "median advance over demand-driven under total_service_ms. Meaningful "
            "scientific advance for a top-tier *performance* paper is not established; "
            "certification-service contribution remains the stronger framing."
        )
        redesign = (
            "Tighten envelopes / certificate-directed gains on realistic sizes; "
            "keep exact-mode speedup claims banned until a holdout confirmatory "
            "shows paired service ratios > 1 with independent scenario count."
        )
    else:
        decision = "NO_GO_NARROW"
        rationale = (
            "No meaningful exact-mode reduction vs demand-driven after checker cost; "
            "narrow to exact / incremental algorithm contribution without certified-lazy "
            "performance claims."
        )
        redesign = "Pivot manuscript emphasis or redesign envelopes before G5."

    # If we somehow beat demand on states but not service (checker overhead), stay ITERATE.
    if decision == "GO_CONDITIONAL" and not service_faster_than_demand:
        decision = "ITERATE"
        rationale = (
            "State savings exist in places, but equal-service totals (incl. evidence "
            "checker) do not beat demand-driven on median — do not claim performance GO."
        )

    g2["decision"] = decision
    g2["rationale"] = rationale
    g2["proposed_redesign"] = redesign
    return g2


def summarize_g3g4(dyn_rows, casa_meta, cfg, g2_decision):
    median = conventional_median
    validity_fail = [r for r in dyn_rows if not r.get("validity_ok", True)]
    by_method = {}
    for r in dyn_rows:
        by_method.setdefault(r["method"], []).append(r["T_ms"])
    med = {m: median(vs) for m, vs in by_method.items()}
    dyn = med.get("cert-dynamic")
    static = med.get("cert-static")
    selective = med.get("selective-demand")
    demand = med.get("demand-driven")

    dyn_beats_static = dyn is not None and static is not None and dyn < static
    dyn_beats_selective = dyn is not None and selective is not None and dyn < selective
    dyn_beats_demand = dyn is not None and demand is not None and dyn < demand

    # Paired ratios at matched (seed, revisions)
    paired = {}
    buckets = {}
    for r in dyn_rows:
        buckets.setdefault((r["seed"], r["revisions"]), {})[r["method"]] = r["T_ms"]
    for base in ("cert-static", "selective-demand", "demand-driven"):
        ratios = []
        for vals in buckets.values():
            a, b = vals.get(base), vals.get("cert-dynamic")
            if a is None or b is None or b == 0:
                continue
            ratios.append(a / b)
        paired[f"{base}_over_cert_dynamic"] = median(ratios)

    if validity_fail:
        decision = "NO_GO"
        rationale = "Dynamic/static certified validity failures — block dynamic campaign."
        redesign = "Fix dynamic session correctness."
    elif dyn_beats_static and dyn_beats_selective and dyn_beats_demand:
        decision = "GO_CONDITIONAL"
        rationale = (
            "Seeded dynamic reuse beats static certified, selective, and demand "
            "on median lifecycle T_M under equal-service timing with implemented "
            "origin diversification. Still neighborhood-only for Casablanca; "
            "authorize confirmatory-v2 only after independent gate review."
        )
        redesign = None
    elif dyn_beats_static and not (dyn_beats_selective and dyn_beats_demand):
        decision = "ITERATE"
        rationale = (
            "Genuine seeded reuse improves on cold static certified ablation, but "
            "does not yet beat selective-demand / demand-driven lifecycle medians. "
            "Dynamic certification remains scientifically useful as a correctness/"
            "maintenance contribution; not yet a top-tier performance campaign."
        )
        redesign = (
            "Measure witness survival and seeded expand savings on larger revisions; "
            "do not authorize 11B controller without separate request."
        )
    else:
        decision = "NO_GO_NARROW"
        rationale = (
            "Dynamic maintenance did not beat static certified refinement on median "
            "T_M. Document negative; emphasize static certification services."
        )
        redesign = "Invest in proved partial reuse or pivot away from dynamic performance."

    return {
        "validity_mandatory": "PASS" if not validity_fail else "FAIL",
        "n_validity_failures": len(validity_fail),
        "n_rows": len(dyn_rows),
        "median_T_ms": med,
        "paired_median_ratios": paired,
        "dyn_beats_static": dyn_beats_static,
        "dyn_beats_selective": dyn_beats_selective,
        "dyn_beats_demand": dyn_beats_demand,
        "casablanca": casa_meta,
        "decision": decision,
        "rationale": rationale,
        "proposed_redesign": redesign,
        "config": cfg.get("name"),
        "g2_decision_v2": g2_decision,
        "substep_11B": "NOT_AUTHORIZED",
        "timing_contract": "dart-ev-timing-v2",
        "origin_diversification": "implemented",
    }


def write_outputs(static_rows, dyn_rows, casa_rows, g2, g3g4, casa_meta, cfg):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = static_rows + dyn_rows + casa_rows
    summary = {
        "step": "14R-G",
        "config": cfg.get("name"),
        "timing_contract": "dart-ev-timing-v2",
        "g2": g2,
        "g3g4": g3g4,
        "casablanca": casa_meta,
        "n_rows_total": len(all_rows),
        "n_static_rows": len(static_rows),
        "n_dynamic_rows": len(dyn_rows),
        "n_casablanca_rows": len(casa_rows),
        "independent_city_networks": "PENDING_USER_DOWNLOAD_AUTH",
        "historical_pilots_preserved": [
            "results/v2/static_pilot/",
            "results/v2/dynamic_pilot/",
        ],
    }
    (OUT_DIR / "rows.json").write_text(json.dumps(all_rows, indent=2), encoding="utf-8")
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    report = [
        "# Revised scientific pilots (STEP 14R-G)",
        "",
        f"**Config:** `{cfg.get('name')}`",
        f"**Timing:** `dart-ev-timing-v2`",
        f"**G2 decision:** `{g2['decision']}`",
        f"**G3/G4 decision:** `{g3g4['decision']}`",
        f"**Validity G2 / G3:** `{g2['validity_mandatory']}` / `{g3g4['validity_mandatory']}`",
        "",
        "## G2 rationale",
        "",
        g2["rationale"],
        "",
        "## G2 key measurements (panels A+B exact uncapped, cert-chrono-incr)",
        "",
        f"- Median states cert / demand: {g2['median_states_cert_chrono_incr']} / {g2['median_states_demand']}",
        f"- Median service ms cert / index / demand: "
        f"{g2['median_total_service_ms_cert']} / {g2['median_total_service_ms_index']} / "
        f"{g2['median_total_service_ms_demand']}",
        f"- Median solver-only ms cert: {g2['median_total_solver_ms_cert']}",
        f"- Median checker ms: {g2['median_checker_ms']}",
        f"- Paired median demand/cert service: {g2['median_paired_ratio_demand_over_cert_service']}",
        f"- Known-charge / tolerance / capped: "
        f"{g2['n_known_charge_certified']} / {g2['n_tolerance_met']} / {g2['n_capped_early_decisions']}",
        "",
        "## G3/G4 rationale",
        "",
        g3g4["rationale"],
        "",
        "## Median lifecycle T_M",
        "",
    ]
    for m, v in sorted((g3g4.get("median_T_ms") or {}).items()):
        report.append(f"- `{m}`: {v}")
    report += [
        "",
        "## Casablanca neighborhood",
        "",
        f"- {casa_meta}",
        "",
        "## Redesign",
        "",
        f"- G2: {g2.get('proposed_redesign') or '_None._'}",
        f"- G3/G4: {g3g4.get('proposed_redesign') or '_None._'}",
        "",
        "All rows preserved. Oracle validation outside method timers. "
        "Historical static/dynamic pilot deposits not rewritten.",
    ]
    (OUT_DIR / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    g2_path = ROOT / "docs" / "research_v2" / "G2_DECISION_v2.md"
    g2_path.write_text(
        f"""# Gate G2 decision v2 (STEP 14R-G)

**Pilot:** `{cfg.get('name')}`  
**Decision:** `{g2['decision']}`  
**Validity:** `{g2['validity_mandatory']}`  
**Timing contract:** `dart-ev-timing-v2`  
**Supersedes comparability of:** historical `G2_DECISION.md` timing (deposit preserved)

## Supporting measurements

| Metric | Value |
|---|---|
| Median cert-chrono-incr states / demand states | {g2['median_states_cert_chrono_incr']} / {g2['median_states_demand']} |
| Median service ms cert / index / demand | {g2['median_total_service_ms_cert']} / {g2['median_total_service_ms_index']} / {g2['median_total_service_ms_demand']} |
| Median solver-only ms cert | {g2['median_total_solver_ms_cert']} |
| Median checker ms | {g2['median_checker_ms']} |
| Paired median demand/cert (service) | {g2['median_paired_ratio_demand_over_cert_service']} |
| Paired median demand/cert (solver) | {g2['median_paired_ratio_demand_over_cert_solver']} |
| Paired median chrono/certdir (solver) | {g2['median_paired_ratio_chrono_over_certdir_solver']} |
| Known-charge certified | {g2['n_known_charge_certified']} |
| Tolerance met | {g2['n_tolerance_met']} |
| Capped early decisions | {g2['n_capped_early_decisions']} |
| Validity failures | {g2['n_validity_failures']} |
| Casablanca panel | {casa_meta.get('status')} |

## Rationale

{g2['rationale']}

## Redesign proposal

{g2.get('proposed_redesign') or '_None._'}

## Note

No confirmatory-v1 execution. No city-scale Casablanca campaign. Exact-mode speedup claims remain banned unless this gate is GO_CONDITIONAL **and** an independently reviewed confirmatory-v2 confirms holdout ratios.
""",
        encoding="utf-8",
    )

    g34_path = ROOT / "docs" / "research_v2" / "G3G4_DECISION_v2.md"
    g34_path.write_text(
        f"""# Gates G3/G4 decision v2 (STEP 14R-G)

**Pilot:** `{cfg.get('name')}`  
**Decision:** `{g3g4['decision']}`  
**Validity:** `{g3g4['validity_mandatory']}`  
**G2 v2 context:** `{g2['decision']}`  
**11B:** `{g3g4['substep_11B']}`  
**Timing contract:** `dart-ev-timing-v2`  
**Origin diversification:** implemented (repeat fraction on primary; remainder alternates)

## Median T_M (lifecycle)

| Method | Median T_ms |
|---|---|
"""
        + "\n".join(
            f"| `{m}` | {v} |"
            for m, v in sorted((g3g4.get("median_T_ms") or {}).items())
        )
        + f"""

## Paired median ratios (baseline / cert-dynamic)

{json.dumps(g3g4.get('paired_median_ratios'), indent=2)}

## Flags

- dyn beats static: `{g3g4['dyn_beats_static']}`
- dyn beats selective: `{g3g4['dyn_beats_selective']}`
- dyn beats demand: `{g3g4['dyn_beats_demand']}`
- Casablanca: `{casa_meta.get('status')}`

## Rationale

{g3g4['rationale']}

## Redesign

{g3g4.get('proposed_redesign') or '_None._'}

## Note

Historical `G3G4_DECISION.md` preserved. No 11B adaptive controller without separate authorization. No confirmatory-v1.
""",
        encoding="utf-8",
    )
    return OUT_DIR


def run_pilot(config_path=None):
    cfg = load_config(config_path)
    static_rows = []
    static_rows.extend(run_static_panel(cfg, "A_tiny_correctness"))
    static_rows.extend(run_static_panel(cfg, "B_medium_characterization"))
    static_rows.extend(run_external_panel(cfg))
    dyn_rows = run_dynamic_panel(cfg)
    casa_rows, casa_meta = run_casablanca_panel(cfg)
    g2 = summarize_g2(static_rows, casa_meta, cfg)
    g3g4 = summarize_g3g4(dyn_rows, casa_meta, cfg, g2["decision"])
    out = write_outputs(static_rows, dyn_rows, casa_rows, g2, g3g4, casa_meta, cfg)
    return {
        "summary": {"g2": g2, "g3g4": g3g4, "casablanca": casa_meta},
        "out_dir": str(out),
        "n_rows": len(static_rows) + len(dyn_rows) + len(casa_rows),
    }


if __name__ == "__main__":
    result = run_pilot()
    print(json.dumps({
        "out_dir": result["out_dir"],
        "n_rows": result["n_rows"],
        "g2": result["summary"]["g2"]["decision"],
        "g3g4": result["summary"]["g3g4"]["decision"],
        "casablanca": result["summary"]["casablanca"].get("status"),
    }, indent=2))
