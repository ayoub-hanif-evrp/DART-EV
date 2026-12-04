"""Equal-service adapters for exact and approximate charging-access methods.

Review step 6.  Every exact adapter returns the same output contract for a
chosen service; approximate menu adapters return the same shape with
``exact=False``.  Timing and cost boundaries are recorded separately by
``benchmark_boundaries``; this module owns only the service replies.

Exact methods: compressed top-k Index (repair or rebuild), sparse all-site
Index (output truncated to the requested k), DemandDrivenBackward (with
witness reconstruction when the witness service is selected) and
ForwardModel.  Approximate method: physical route menus from
``menu_replay`` (frozen protocol).  At equal thresholds, alternative valid
site IDs / witnesses are accepted; thresholds themselves must agree.
"""

from dataclasses import dataclass
from time import perf_counter_ns

from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel, replay_arcs
from dart_ev.incremental.index import Index
from dart_ev.incremental.reference import full_direct
from dart_ev.realism.menu_replay import generate_menu, price_menu


SERVICES = ("rank_thresholds", "thresholds_witnesses", "known_battery", "battery_sweep")
EXACT_METHODS = (
    "index-topk",
    "index-rebuild",
    "index-allsite",
    "demand-driven",
    "forward",
)
APPROX_METHODS = ("menu-physical",)


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def _status(thresholds, k):
    if len(thresholds) < k:
        return "insufficient_sites"
    return "ok"


def _normalize_thresholds(rows):
    return sorted(({"site": int(r["site"]), "threshold_wh": int(r["threshold_wh"])}
                   for r in rows), key=lambda r: (r["threshold_wh"], r["site"]))


@dataclass
class ServiceReply:
    method: str
    service: str
    exact: bool
    status: str
    k: int
    thresholds: list
    witnesses: list | None
    known: dict | None
    sweep: list | None
    components_ms: dict

    def to_dict(self):
        return {
            "method": self.method, "service": self.service, "exact": self.exact,
            "status": self.status, "k": self.k, "thresholds": self.thresholds,
            "witnesses": self.witnesses, "known": self.known, "sweep": self.sweep,
            "components_ms": self.components_ms,
        }


class ExactAdapter:
    """One graph revision, identical service surface for every exact method."""

    def __init__(self, method, graph, k, *, all_sites=False, existing_index=None):
        if method not in EXACT_METHODS:
            raise ValueError(f"unknown exact method {method}")
        self.method = method
        self.graph = graph
        self.k = k
        self.all_sites = all_sites
        self._index = None
        self._demand = None
        self._forward = None
        self._prep_ms = 0.0
        self._wrapped_existing_index = False
        if existing_index is not None:
            if method not in {"index-topk", "index-rebuild", "index-allsite"}:
                raise ValueError("existing_index only valid for index methods")
            if existing_index.graph is not graph:
                raise ValueError("existing_index graph identity mismatch")
            self._index = existing_index
            self._wrapped_existing_index = True
            return
        self._prepare()

    @classmethod
    def wrap_index(cls, method, index, k, *, all_sites=False):
        """Query an already maintained Index without constructing a new one."""
        return cls(method, index.graph, k, all_sites=all_sites, existing_index=index)

    def _prepare(self):
        started = perf_counter_ns()
        if self.method in {"index-topk", "index-rebuild"}:
            self._index = Index(self.graph, self.k, all_sites=False)
        elif self.method == "index-allsite":
            self._index = Index(self.graph, self.k, all_sites=True)
        elif self.method == "demand-driven":
            self._demand = DemandDrivenBackward(self.graph, self.k)
        else:
            self._forward = ForwardModel(self.graph)
        self._prep_ms = _ms(started)
        self._wrapped_existing_index = False

    def rebuild(self):
        """Cold re-preparation on the same graph (rebuild / new ForwardModel)."""
        if self._wrapped_existing_index:
            raise ValueError("cannot rebuild() an adapter that wraps a maintained index")
        self._prepare()

    def rank_thresholds(self, source, *, witnesses=False):
        started = perf_counter_ns()
        if self._index is not None:
            labels = self._index.labels(source)
            thresholds = [{"site": label.site, "threshold_wh": label.need_wh} for label in labels]
            wit = None
            if witnesses:
                wit_started = perf_counter_ns()
                wit = [self._index.witness(source, label.site) for label in labels]
                witness_ms = _ms(wit_started)
            else:
                witness_ms = 0.0
            eval_ms = _ms(started) - witness_ms
        elif self._demand is not None:
            labels = self._demand.labels(source)
            thresholds = [{"site": label.site, "threshold_wh": label.need_wh} for label in labels]
            wit = None
            if witnesses:
                wit_started = perf_counter_ns()
                wit = [self._demand.witness(source, label.site) for label in labels]
                witness_ms = _ms(wit_started)
            else:
                witness_ms = 0.0
            eval_ms = _ms(started) - witness_ms
        else:
            ranked = self._forward.rank_thresholds(source, self.k, witnesses=witnesses)
            thresholds = [{"site": r["site"], "threshold_wh": r["threshold_wh"]} for r in ranked]
            wit = [r["witness"] for r in ranked] if witnesses else None
            witness_ms = 0.0 if not witnesses else None
            eval_ms = _ms(started)
        thresholds = _normalize_thresholds(thresholds)
        return ServiceReply(
            method=self.method,
            service="thresholds_witnesses" if witnesses else "rank_thresholds",
            exact=True,
            status=_status(thresholds, self.k),
            k=self.k,
            thresholds=thresholds,
            witnesses=wit,
            known=None,
            sweep=None,
            components_ms={
                "solver_preparation_ms": self._prep_ms,
                "threshold_evaluation_ms": eval_ms,
                "witness_reconstruction_ms": witness_ms,
            },
        )

    def known_battery(self, source, battery, *, witnesses=False):
        started = perf_counter_ns()
        if self._forward is not None:
            reply = self._forward.known_charge(source, battery, self.k, witnesses=witnesses)
            known = {
                "battery_wh": battery,
                "status": reply["status"],
                "reachable_sites": list(reply["reachable_sites"]),
                "n_reachable_capped": reply["n_reachable_capped"],
            }
            wit = reply["witnesses"] if witnesses else None
            eval_ms = _ms(started)
            witness_ms = 0.0
        else:
            # Equivalent known-charge from thresholds: count sites with need <= battery.
            base = self.rank_thresholds(source, witnesses=witnesses)
            reachable = [row for row in base.thresholds if row["threshold_wh"] <= battery]
            known = {
                "battery_wh": battery,
                "status": "ok" if len(reachable) >= self.k else "unreachable",
                "reachable_sites": [row["site"] for row in reachable[: self.k]],
                "n_reachable_capped": min(len(reachable), self.k),
            }
            wit = None
            if witnesses:
                wit = [w for w in (base.witnesses or []) if w["threshold_wh"] <= battery][: self.k]
            eval_ms = base.components_ms["threshold_evaluation_ms"]
            witness_ms = base.components_ms["witness_reconstruction_ms"] or 0.0
            # Re-attribute wall time of this call to evaluation if witnesses were free.
            if witnesses is False:
                eval_ms = _ms(started)
        return ServiceReply(
            method=self.method,
            service="known_battery",
            exact=True,
            status=known["status"] if known["n_reachable_capped"] >= self.k or known["status"] == "ok"
            else "unreachable",
            k=self.k,
            thresholds=[],
            witnesses=wit,
            known=known,
            sweep=None,
            components_ms={
                "solver_preparation_ms": self._prep_ms,
                "threshold_evaluation_ms": eval_ms,
                "witness_reconstruction_ms": witness_ms,
            },
        )

    def battery_sweep(self, source, batteries, *, witnesses=False):
        started = perf_counter_ns()
        sweep = []
        wit_total = 0.0
        for battery in batteries:
            reply = self.known_battery(source, battery, witnesses=witnesses)
            sweep.append(reply.known | ({"witnesses": reply.witnesses} if witnesses else {}))
            wit_total += reply.components_ms.get("witness_reconstruction_ms") or 0.0
        return ServiceReply(
            method=self.method,
            service="battery_sweep",
            exact=True,
            status="ok",
            k=self.k,
            thresholds=[],
            witnesses=None,
            known=None,
            sweep=sweep,
            components_ms={
                "solver_preparation_ms": self._prep_ms,
                "threshold_evaluation_ms": _ms(started) - wit_total,
                "witness_reconstruction_ms": wit_total,
                "sweep_calls": len(batteries),
            },
        )


class MenuAdapter:
    """Approximate physical-menu service; never claimed exact."""

    def __init__(self, view, origin_key, graph, source, sites, *, limit=2):
        self.method = "menu-physical"
        self.view = view
        self.origin_key = origin_key
        self.graph = graph
        self.source = source
        self.sites = list(sites)
        self.limit = limit
        started = perf_counter_ns()
        self.menu = generate_menu(graph, source, self.sites, limit)
        self._gen_ms = _ms(started)

    def rank_thresholds(self, *, witnesses=False):
        started = perf_counter_ns()
        priced, _ = price_menu(self.view, self.origin_key, self.menu)
        thresholds = _normalize_thresholds(
            [{"site": site, "threshold_wh": value} for site, value in priced.items()])
        return ServiceReply(
            method=self.method,
            service="rank_thresholds",
            exact=False,
            status=_status(thresholds, min(len(self.sites), max(1, len(thresholds)))),
            k=len(thresholds),
            thresholds=thresholds,
            witnesses=None,
            known=None,
            sweep=None,
            components_ms={
                "menu_generation_ms": self._gen_ms,
                "threshold_evaluation_ms": _ms(started),
                "witness_reconstruction_ms": 0.0,
                "menu_size": {str(s): len(p) for s, p in self.menu.items()},
                "menu_limit": self.limit,
            },
        )


def equivalent_thresholds(left, right):
    """Ordered threshold values must agree; tied site IDs may differ."""
    return [row["threshold_wh"] for row in left] == [row["threshold_wh"] for row in right]


def valid_topk(reply_thresholds, direct_at_source, k):
    """Reply is a valid top-k frontier of the all-site map (ties allowed)."""
    expected_values = sorted(direct_at_source.values())[:k]
    got_values = [row["threshold_wh"] for row in reply_thresholds]
    if got_values != expected_values:
        return False
    for row in reply_thresholds:
        if direct_at_source.get(row["site"]) != row["threshold_wh"]:
            return False
    return True


def validate_witness(graph, source, threshold, witness):
    """Legal, feasible at the reported threshold; site unreachable one tick below."""
    replay = replay_arcs(graph, source, threshold, witness["arc_ids"])
    if witness["site"] not in graph.terminals[replay["terminal_state"]]:
        return False
    if replay["minimum_wh"] < graph.grid.reserve_wh:
        return False
    if threshold > graph.grid.reserve_wh:
        model = ForwardModel(graph)
        if witness["site"] in model.sites_at(threshold - 1, source):
            return False
    return True


def cross_check_exact(graph, source, k, batteries=None):
    """All exact adapters agree with the independent all-site direct inverse."""
    direct = full_direct(graph)
    expected = sorted(({"site": site, "threshold_wh": need}
                       for site, need in direct[source].items()),
                      key=lambda r: (r["threshold_wh"], r["site"]))[:k]
    expected_values = [r["threshold_wh"] for r in expected]
    report = {"source": source, "k": k, "expected": expected, "methods": {}, "mismatches": []}
    for method in EXACT_METHODS:
        if method == "index-rebuild":
            # Same Index construction as index-topk on a static graph; rebuild
            # is a lifecycle mode exercised by OnlineIndex, not a different
            # static answer.  Validated as index-topk here.
            adapter = ExactAdapter("index-topk", graph, k)
            name = "index-rebuild(=topk-on-static)"
        else:
            adapter = ExactAdapter(method, graph, k, all_sites=(method == "index-allsite"))
            name = method
        reply = adapter.rank_thresholds(source, witnesses=True)
        report["methods"][name] = reply.to_dict()
        if not valid_topk(reply.thresholds, direct[source], k):
            report["mismatches"].append({"method": name, "kind": "thresholds",
                                         "got": reply.thresholds, "expected": expected})
        for witness in reply.witnesses or []:
            if not validate_witness(graph, source, witness["threshold_wh"], witness):
                report["mismatches"].append({"method": name, "kind": "witness",
                                             "site": witness["site"]})
        if batteries:
            sweep = adapter.battery_sweep(source, batteries, witnesses=False)
            for cell in sweep.sweep:
                reachable = sum(1 for v in direct[source].values() if v <= cell["battery_wh"])
                if cell["n_reachable_capped"] != min(reachable, k):
                    report["mismatches"].append({"method": name, "kind": "known",
                                                 "battery": cell["battery_wh"],
                                                 "got": cell["n_reachable_capped"],
                                                 "expected": min(reachable, k)})
    return report
