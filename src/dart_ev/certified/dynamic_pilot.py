"""STEP 11 dynamic pilot runner (Gates G3/G4). No 11B controller."""

from __future__ import annotations

import json
import os
import random
from pathlib import Path
from time import perf_counter_ns

import yaml

from dart_ev.certified import CertifiedRequest, SolveMode
from dart_ev.certified.dynamic_repair import DynamicCertifiedSession
from dart_ev.certified.static_pilot import make_synthetic_graph, oracle_validate_exact_thresholds
from dart_ev.certified.timing_contract import conventional_median, ms_since
from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache
from dart_ev.incremental import Arc, Batch, Index
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.reference import full_direct


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "configs" / "cert_dynamic_pilot_v1.yaml"


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def load_config(path=None):
    path = Path(path or DEFAULT_CONFIG)
    with path.open(encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    cfg["_config_path"] = str(path)
    return cfg


def _make_edit(rng, graph, kind, next_id):
    """Non-repeating edit; returns (batch, meta)."""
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
    # mixed: upsert new arc if possible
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


class _MethodDriver:
    def __init__(self, name, graph, k, source):
        self.name = name
        self.graph = graph
        self.k = k
        self.source = source
        self.B = 0.0
        self.Q = []  # per revision query costs including cold as Q0 after B
        self.U = []  # per revision update costs
        self.validity_ok = True
        self.prefix_totals = []
        self._index = None
        self._demand = None
        self._selective = None
        self._snapshot = None
        self._session = None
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
            req = CertifiedRequest(source=self.source, k=self.k, mode=SolveMode.EXACT)
            self._session = DynamicCertifiedSession(self.graph, req, reuse=False)
        elif self.name == "cert-dynamic":
            req = CertifiedRequest(source=self.source, k=self.k, mode=SolveMode.EXACT)
            self._session = DynamicCertifiedSession(self.graph, req, reuse=True)
        else:
            raise ValueError(self.name)
        self.B = _ms(t0)

    def query_batch(self, n_queries, repeat_frac, rng):
        t0 = perf_counter_ns()
        threshold_rows = None
        n_repeat = max(1, int(round(n_queries * float(repeat_frac))))
        for i in range(n_queries):
            _repeated = i < n_repeat
            src = self.source
            if self.name == "index-topk":
                labels = self._index.labels(src)
                threshold_rows = [{"threshold_wh": lab.need_wh} for lab in labels]
            elif self.name == "demand-driven":
                threshold_rows = [
                    {"threshold_wh": v} for v, _ in self._demand.thresholds(src)
                ]
            elif self.name == "selective-demand":
                threshold_rows = [
                    {"threshold_wh": v} for v, _ in self._selective.thresholds(src)
                ]
            elif self.name == "snapshot-cache":
                rows, _ = self._snapshot.query_thresholds(self.graph, src, self.k)
                threshold_rows = [
                    {"threshold_wh": r["threshold_wh"]} for r in rows
                ]
            elif self.name in {"cert-static", "cert-dynamic"}:
                result = self._session.certify()
                threshold_rows = [
                    {
                        "threshold_wh": r.lower if r.exact else None,
                        "L": r.lower,
                        "U": r.upper,
                    }
                    for r in result.ranks
                ]
            else:
                raise ValueError(self.name)
            _ = _repeated  # batch includes repeated + later samples (timing contract)
        q = ms_since(t0)
        self.Q.append(q)
        t_or = perf_counter_ns()
        if not oracle_validate_exact_thresholds(
            self.graph, self.source, self.k, threshold_rows or [],
        ):
            self.validity_ok = False
        self._last_oracle_ms = ms_since(t_or)
        return threshold_rows

    def update(self, batch, meta):
        t0 = perf_counter_ns()
        if self.name == "index-topk":
            # Index.apply mutates graph — but graph is already mutated by pilot harness.
            # Sync repair like STEP 04 harness.
            from dart_ev.comparators.harness import _repair_index_after_external
            dirty = meta.get("dirty") or set()
            _repair_index_after_external(self._index, dirty)
        elif self.name == "demand-driven":
            pass  # clears on revision sync
        elif self.name == "selective-demand":
            self._selective.observe_apply(meta.get("dirty") or set(), batch)
        elif self.name == "snapshot-cache":
            pass  # digest miss on revision
        elif self.name in {"cert-static", "cert-dynamic"}:
            self._session.on_graph_revision(
                meta.get("dirty") or set(),
                n_arcs=meta.get("n_arc_edits", 0),
                n_terms=meta.get("n_terminal_edits", 0),
            )
        u = ms_since(t0)
        self.U.append(u)
        return u

    def cumulative(self):
        total = self.B
        prefixes = []
        # After cold, Q0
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


def _apply_shared(graph, batch):
    dirty, n_arcs, n_terms = graph.apply(batch)
    return dirty, n_arcs, n_terms


def run_nonrepeating_panel(cfg):
    panel = cfg["panels"]["synthetic_nonrepeating"]
    rows = []
    kinds = panel["edit_kinds"]
    for seed in panel["seeds"]:
        for m_revs in panel["revision_counts"]:
            base = make_synthetic_graph(
                seed,
                layers_choices=panel["graph"]["layers"],
                width_choices=panel["graph"]["width"],
                capacity_choices=panel["graph"]["capacity_choices"],
                reserve_max=panel["graph"]["reserve_max"],
            )
            # One shared graph; methods share mutations (fair lifecycle)
            graph = base
            next_id = max(graph.arcs, default=-1) + 1
            rng = random.Random(seed * 1000 + m_revs)
            drivers = {
                name: _MethodDriver(name, graph, panel["k"], panel["source"])
                for name in panel["methods"]
            }
            # Cold queries Q0
            for d in drivers.values():
                d.query_batch(panel["queries_per_revision"], panel["repeated_query_fraction"], rng)

            pending_restore = None
            for j in range(m_revs):
                if pending_restore is not None:
                    batch = Batch(upsert=(pending_restore,))
                    meta = {"kind": "delete_restore", "phase": "restore", "changed_arcs": 1,
                            "n_arcs_before": len(graph.arcs)}
                    pending_restore = None
                else:
                    kind = kinds[j % len(kinds)]
                    batch, meta = _make_edit(rng, graph, kind, next_id)
                    if meta.get("next_id"):
                        next_id = meta["next_id"]
                    if meta.get("restore") is not None and meta.get("phase") == "delete":
                        pending_restore = meta["restore"]

                dirty, n_arc_edits, n_term_edits = _apply_shared(graph, batch)
                changed_frac = (meta.get("changed_arcs") or 0) / max(1, meta.get("n_arcs_before") or 1)
                affected_frac = len(dirty) / max(1, len(graph.states))
                meta_u = {
                    "dirty": dirty,
                    "changed_arc_fraction": changed_frac,
                    "affected_state_fraction": affected_frac,
                    "n_arc_edits": n_arc_edits,
                    "n_terminal_edits": n_term_edits,
                    "edit_kind": meta.get("kind"),
                }
                for d in drivers.values():
                    d.update(batch, meta_u)
                    d.query_batch(
                        panel["queries_per_revision"],
                        panel["repeated_query_fraction"],
                        rng,
                    )

            for name, d in drivers.items():
                total = d.cumulative()
                rows.append({
                    "panel": "synthetic_nonrepeating",
                    "seed": seed,
                    "revisions": m_revs,
                    "method": name,
                    "B_ms": d.B,
                    "Q_ms": list(d.Q),
                    "U_ms": list(d.U),
                    "T_ms": total,
                    "prefix_T_ms": list(d.prefix_totals),
                    "validity_ok": d.validity_ok,
                    "k": panel["k"],
                    "n_states": len(graph.states),
                    "n_arcs": len(graph.arcs),
                })
    return rows


def run_repeating_panel(cfg):
    panel = cfg["panels"]["synthetic_repeating"]
    rows = []
    for seed in panel["seeds"]:
        graph = make_synthetic_graph(
            seed,
            layers_choices=[3, 4],
            width_choices=[2, 3],
            capacity_choices=[20, 28],
            reserve_max=2,
        )
        if not graph.arcs:
            continue
        arc_id = min(graph.arcs)
        original = graph.arcs[arc_id].arc
        rng = random.Random(seed)
        drivers = {
            name: _MethodDriver(name, graph, panel["k"], panel["source"])
            for name in panel["methods"]
        }
        for d in drivers.values():
            d.query_batch(2, 0.5, rng)
        for _ in range(panel["cycles"]):
            # restrict
            dirty, _, _ = _apply_shared(graph, Batch(delete=(arc_id,)))
            for d in drivers.values():
                d.update(Batch(delete=(arc_id,)), {"dirty": dirty, "changed_arcs": 1, "n_arcs_before": 1})
                d.query_batch(2, 0.5, rng)
            # reopen
            dirty, _, _ = _apply_shared(graph, Batch(upsert=(original,)))
            for d in drivers.values():
                d.update(Batch(upsert=(original,)), {"dirty": dirty, "changed_arcs": 1, "n_arcs_before": 1})
                d.query_batch(2, 0.5, rng)
        for name, d in drivers.items():
            total = d.cumulative()
            rows.append({
                "panel": "synthetic_repeating",
                "seed": seed,
                "revisions": panel["cycles"] * 2,
                "method": name,
                "B_ms": d.B,
                "Q_ms": list(d.Q),
                "U_ms": list(d.U),
                "T_ms": total,
                "prefix_T_ms": list(d.prefix_totals),
                "validity_ok": d.validity_ok,
                "k": panel["k"],
            })
    return rows


def summarize(rows, casa_meta, cfg):
    median = conventional_median

    validity_fail = [r for r in rows if not r.get("validity_ok", True)]
    nonrep = [r for r in rows if r["panel"] == "synthetic_nonrepeating"]
    by_method = {}
    for r in nonrep:
        by_method.setdefault(r["method"], []).append(r["T_ms"])

    med = {m: median(vs) for m, vs in by_method.items()}
    dyn = med.get("cert-dynamic")
    static = med.get("cert-static")
    selective = med.get("selective-demand")
    demand = med.get("demand-driven")

    # Prefix break-even sketch: at max revisions, compare dyn vs static
    max_rev_rows = [r for r in nonrep if r["revisions"] == max(cfg["panels"]["synthetic_nonrepeating"]["revision_counts"])]
    prefix_note = {}
    for method in ("cert-dynamic", "cert-static", "selective-demand", "demand-driven"):
        pref = [r["prefix_T_ms"] for r in max_rev_rows if r["method"] == method and r["prefix_T_ms"]]
        if pref:
            # median last prefix
            prefix_note[method] = median([p[-1] for p in pref])

    dyn_beats_static = dyn is not None and static is not None and dyn < static
    dyn_beats_selective = dyn is not None and selective is not None and dyn < selective

    if validity_fail:
        decision = "NO_GO"
        rationale = "Dynamic/static certified validity failures — block Step 12+ performance path."
        redesign = "Fix dynamic session correctness before further pilots."
    elif dyn_beats_static and dyn_beats_selective:
        decision = "GO_CONDITIONAL"
        rationale = (
            "Dynamic maintenance beat both static certified refine and selective cache on "
            "median synthetic T_M; still no Casablanca evidence; keep G2 exact-speedup ban."
        )
        redesign = None
    elif dyn_beats_static and not dyn_beats_selective:
        decision = "ITERATE"
        rationale = (
            "Dynamic reuse beats static certified ablation sometimes, but not selective/"
            "demand baselines after full lifecycle costs. Center paper on static certification "
            "services or improve invalidation reuse before a major dynamic campaign."
        )
        redesign = (
            "Reduce full-clear frequency with proved worsening-only reuse; measure survival "
            "rates; do not authorize 11B without separate request."
        )
    else:
        decision = "NO_GO_NARROW"
        rationale = (
            "Dynamic maintenance did not beat static certified refinement on median T_M "
            "(expected under conservative invalidate-all). Document negative; reconsider "
            "centering the paper on static certified decisions / exact incremental DART-EV."
        )
        redesign = (
            "Either invest in proved partial reuse (Step 10 extension) or pivot manuscript "
            "emphasis away from dynamic certification performance."
        )

    return {
        "validity_mandatory": "PASS" if not validity_fail else "FAIL",
        "n_validity_failures": len(validity_fail),
        "n_rows": len(rows),
        "median_T_ms": med,
        "prefix_median_T_at_max_revisions": prefix_note,
        "dyn_beats_static": dyn_beats_static,
        "dyn_beats_selective": dyn_beats_selective,
        "casablanca": casa_meta,
        "decision": decision,
        "rationale": rationale,
        "proposed_redesign": redesign,
        "config": cfg.get("name"),
        "g2_context": cfg.get("g2_context"),
        "substep_11B": "NOT_AUTHORIZED",
    }


def write_outputs(rows, summary, cfg):
    out = ROOT / "results" / "v2" / "dynamic_pilot"
    out.mkdir(parents=True, exist_ok=True)
    (out / "rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = [
        "# Dynamic pilot (STEP 11 / G3–G4)",
        "",
        f"**Config:** `{cfg['name']}`",
        f"**Decision:** `{summary['decision']}`",
        f"**Validity:** `{summary['validity_mandatory']}`",
        f"**11B controller:** `{summary['substep_11B']}`",
        "",
        "## Rationale",
        "",
        summary["rationale"],
        "",
        "## Median lifecycle T_M (synthetic non-repeating)",
        "",
    ]
    for m, v in sorted((summary.get("median_T_ms") or {}).items()):
        lines.append(f"- `{m}`: {v}")
    lines += [
        "",
        "## Prefix totals at max revisions (median)",
        "",
        json.dumps(summary.get("prefix_median_T_at_max_revisions"), indent=2),
        "",
        "## Casablanca",
        "",
        f"- {summary['casablanca']}",
        "",
        "## Redesign",
        "",
        summary.get("proposed_redesign") or "_None._",
        "",
        "All rows preserved in `rows.json`. Cost model: "
        "`T_M = B_M + Q_M0 + sum_j(U_M,j + Q_M,j)`.",
    ]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    gpath = ROOT / "docs" / "research_v2" / "G3G4_DECISION.md"
    gpath.write_text(
        f"""# Gates G3/G4 decision (STEP 11)

**Pilot:** `{cfg['name']}`  
**Decision:** `{summary['decision']}`  
**Validity:** `{summary['validity_mandatory']}`  
**G2 context:** `{summary.get('g2_context')}`  
**11B:** `{summary['substep_11B']}`

## Median T_M (non-repeating synthetic)

| Method | Median T_ms |
|---|---|
"""
        + "\n".join(f"| `{m}` | {v} |" for m, v in sorted((summary.get("median_T_ms") or {}).items()))
        + f"""

## Flags

- dyn beats static: `{summary['dyn_beats_static']}`
- dyn beats selective: `{summary['dyn_beats_selective']}`
- Casablanca: `{summary['casablanca']}`

## Rationale

{summary['rationale']}

## Redesign

{summary.get('proposed_redesign') or '_None._'}

## Note

No certified-lazy exact speedup claims (G2). No 11B adaptive controller without separate authorization.
""",
        encoding="utf-8",
    )
    return out


def run_pilot(config_path=None):
    cfg = load_config(config_path)
    rows = []
    if cfg["panels"]["synthetic_nonrepeating"].get("enabled", True):
        rows.extend(run_nonrepeating_panel(cfg))
    if cfg["panels"]["synthetic_repeating"].get("enabled", True):
        rows.extend(run_repeating_panel(cfg))
    casa = cfg["panels"].get("casablanca") or {}
    if not os.environ.get(casa.get("require_env", "DART_EV_TEST_NETWORK_JSON")):
        casa_meta = {"status": "SKIPPED", "reason": "missing network env; no download"}
    else:
        casa_meta = {
            "status": "DEFERRED",
            "reason": "env present but Step 11 keeps Casablanca deferred under G2 caps",
        }
    summary = summarize(rows, casa_meta, cfg)
    out = write_outputs(rows, summary, cfg)
    return {"rows": rows, "summary": summary, "out_dir": str(out)}
