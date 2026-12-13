"""Independent certificate checker (STEP 08 / 14R-D / 14R-D1).

Separates:

* ``verification="evidence"`` (default) — certificate verification from
  materialization coverage, admissible frontier bounds, independent L/U rebuild,
  and signed-sample witness replay. Does **not** call ``full_direct``.
* ``verification="oracle"`` — evidence checks plus exhaustive ``full_direct`` /
  forward sandwich (development / research oracle on tractable graphs).

``check_certificate_model`` verifies against any fine reference model, including
an independently initialized ``ImplicitFineGridModel``, using portable physical
keys. ``check_certificate(graph, ...)`` remains the Graph-backed reference path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.certified.certificate_format import CERTIFICATE_FORMAT, request_from_dict
from dart_ev.certified.identity import compute_request_digest
from dart_ev.certified.frontier_bounds import compute_lower_rows, per_site_lower_at
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.rank_certificates import (
    build_rank_intervals,
    exact_service_complete,
    known_charge_decision,
    tolerance_service_complete,
)
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.resource_envelopes import BOUND_POLICIES, optimistic_sites_at
from dart_ev.certified.status_table import KNOWN_STATUSES, STATUS_BY_MODE, WITNESS_POLICY
from dart_ev.certified.witness_bounds import (
    compute_upper_rows,
    per_site_upper_at,
    replay_materialized,
)
from dart_ev.incremental.energy import INF
from dart_ev.incremental.forward_oracle import reachable_forward
from dart_ev.incremental.reference import full_direct

VERIFICATION_EVIDENCE = "evidence"
VERIFICATION_ORACLE = "oracle"
VERIFICATION_MODES = (VERIFICATION_EVIDENCE, VERIFICATION_ORACLE)


@dataclass
class CheckReport:
    accepted: bool
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    checker_ms: float = 0.0
    oracle_ms: float = 0.0
    verification: str = VERIFICATION_EVIDENCE
    checks: dict = field(default_factory=dict)
    used_full_direct: bool = False
    forward_searches: int = 0

    def reject(self, msg: str):
        self.accepted = False
        self.errors.append(msg)

    def to_dict(self):
        return {
            "accepted": self.accepted,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "checker_ms": self.checker_ms,
            "oracle_ms": self.oracle_ms,
            "verification": self.verification,
            "used_full_direct": self.used_full_direct,
            "forward_searches": self.forward_searches,
            "checks": dict(self.checks),
        }


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def _as_phys(raw):
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        return (raw[0], int(raw[1]))
    return None


def _physical_key(model, state):
    if hasattr(model, "physical_key"):
        return model.physical_key(state)
    return (model.location(state), model.layer(state))


def _lookup_state(model, phys):
    if hasattr(model, "state_id"):
        try:
            return model.state_id(phys)
        except KeyError:
            return None
    n = model.n_states() if getattr(model, "states_complete", True) else None
    if n is None:
        n = model.n_states()
    for i in range(n):
        if _physical_key(model, i) == phys:
            return i
    return None


def _ext_le(lo, up):
    """Extended order: finite < +∞; +∞ encoded as None."""
    if lo is None:
        return up is None
    if up is None:
        return True
    return lo <= up


def _is_inf(v):
    return v is None or v is INF


def _rebuild_materialization(model, source, expanded_ids):
    H = MaterializedSubgraph(model, source)
    if source not in H.expanded:
        H.expand(source)
    ordered = sorted(set(expanded_ids), key=lambda s: (model.layer(s), s))
    for state in ordered:
        if state == source:
            continue
        if state not in H.reached:
            raise ValueError(f"claimed expanded state {state} not reached from source")
        if state not in H.expanded:
            H.expand(state)
    return H


def _match_distinct_thresholds(required, witnesses):
    """Assign each required finite threshold a unique site with that threshold."""
    remaining = list(witnesses)
    for tau in required:
        found = None
        for i, w in enumerate(remaining):
            if int(w["threshold_wh"]) == int(tau):
                found = i
                break
        if found is None:
            return False, tau
        remaining.pop(found)
    return True, None


def check_certificate(
    graph,
    certificate: dict,
    *,
    verification: str = VERIFICATION_EVIDENCE,
) -> CheckReport:
    """Graph-backed reference verification (explicit ``GraphReferenceModel``)."""
    return check_certificate_model(
        GraphReferenceModel(graph),
        certificate,
        verification=verification,
        graph=graph,
    )


def check_certificate_model(
    model,
    certificate: dict,
    *,
    verification: str = VERIFICATION_EVIDENCE,
    graph=None,
) -> CheckReport:
    """Verify a certificate against a live fine reference model.

    The model may be an independently initialized implicit fine grid. Expanded
    rows are reconstructed via on-demand successors. Integer IDs in the
    certificate are not assumed portable; physical keys are preferred.
    """
    if verification not in VERIFICATION_MODES:
        raise ValueError(f"unknown verification mode {verification!r}")

    started = perf_counter_ns()
    report = CheckReport(accepted=True, verification=verification)
    report.checks["forward_searches"] = 0

    try:
        _check_model_body(model, certificate, verification, graph, report)
    except Exception as exc:  # noqa: BLE001
        report.reject(f"malformed certificate or verification error: {exc!r}")

    evidence_ms = _ms(started)
    report.checker_ms = round(evidence_ms, 6)
    report.accepted = len(report.errors) == 0
    return report


def _check_model_body(model, certificate, verification, graph, report: CheckReport):
    if not isinstance(certificate, dict):
        report.reject("certificate is not an object")
        return
    if certificate.get("format") != CERTIFICATE_FORMAT:
        report.reject(f"unknown certificate format {certificate.get('format')}")
        return

    try:
        request = request_from_dict(certificate["request"])
    except Exception as exc:  # noqa: BLE001
        report.reject(f"invalid request block: {exc!r}")
        return

    if request.k < 1:
        report.reject("invalid request: k < 1")
    if request.mode.value == "known_charge" and request.starting_charge is None:
        report.reject("invalid request: known_charge requires starting_charge")
    if request.epsilon_ticks < 0:
        report.reject("invalid request: negative epsilon_ticks")

    claim = certificate.get("claim") or {}
    mat = certificate.get("materialization") or {}
    if not isinstance(claim, dict) or not isinstance(mat, dict):
        report.reject("claim/materialization must be objects")
        return

    status = claim.get("status")
    if status not in KNOWN_STATUSES:
        report.reject(f"unknown status {status!r}")
        return
    allowed = STATUS_BY_MODE.get(request.mode.value, frozenset())
    if status not in allowed:
        report.reject(
            f"status {status} incompatible with mode {request.mode.value}"
        )

    # --- identity ---
    live_digest = model.digest()
    if certificate.get("model_digest") != live_digest:
        report.reject("model_digest does not match live model")
    if certificate.get("model_revision") != model.revision:
        report.reject("model_revision does not match live model.revision")
    step_s = getattr(getattr(model, "grid", None), "step_s", None)
    if step_s is None and graph is not None:
        step_s = graph.grid.step_s
    if certificate.get("reference_step_s") != step_s:
        report.reject("reference_step_s mismatch")
    if certificate.get("units") != request.units:
        report.reject("units mismatch between certificate and request")

    source_phys = _as_phys(mat.get("source_physical_key"))
    live_request_digest = compute_request_digest(
        request, live_digest, source_physical_key=source_phys
    )
    if certificate.get("request_digest") != live_request_digest:
        report.reject("request_digest does not match live request + model")
    if claim.get("k") != request.k:
        report.reject("claim.k does not match request.k")
    if claim.get("mode") != request.mode.value:
        report.reject("claim.mode does not match request.mode")
    report.checks["digest_ok"] = not any("digest" in e for e in report.errors)

    policy = mat.get("bound_policy", request.bound_policy)
    if policy not in BOUND_POLICIES:
        report.reject(f"unknown bound_policy {policy}")

    # --- resolve source (physical key preferred) ---
    source = None
    if source_phys is not None:
        source = _lookup_state(model, source_phys)
        if source is None:
            report.reject(f"source physical key {source_phys!r} not in live model")
            return
    else:
        source = int(request.source)
        complete = getattr(model, "states_complete", True)
        if complete and not (0 <= source < model.n_states()):
            report.reject("invalid request: source state id out of range")
            return
        if not complete:
            report.reject(
                "implicit/incomplete model requires source_physical_key "
                "(discovery IDs are not portable)"
            )
            return

    expanded_phys = mat.get("expanded_physical_keys")
    expanded_ids = []
    if expanded_phys:
        for raw in expanded_phys:
            phys = _as_phys(raw)
            if phys is None:
                report.reject("malformed expanded_physical_keys entry")
                continue
            sid = _lookup_state(model, phys)
            # Implicit models allocate targets during successor evaluation.
            # Expand in layer order below; first ensure source is expanded so
            # successors of reached states populate the key map.
            expanded_ids.append((phys, sid))
    else:
        raw_ids = mat.get("expanded_states") or []
        if not raw_ids and status not in {"INVALID_BATTERY", "INVALID_REQUEST"}:
            report.reject("materialization.expanded_states missing")
        for s in raw_ids:
            expanded_ids.append((_physical_key(model, int(s)), int(s)))

    H = None
    recomputed_ranks = None
    if expanded_ids or status in {"INVALID_BATTERY", "INVALID_REQUEST"}:
        if expanded_ids:
            try:
                claimed_phys = {phys for phys, _ in expanded_ids}
                claimed_phys.add(_physical_key(model, source))
                H = MaterializedSubgraph(model, source)
                if source not in H.expanded:
                    H.expand(source)
                progressed = True
                while progressed:
                    progressed = False
                    for sid in list(H.reached):
                        if sid in H.expanded:
                            continue
                        if _physical_key(model, sid) in claimed_phys:
                            H.expand(sid)
                            progressed = True
                missing = [
                    phys for phys in claimed_phys
                    if _lookup_state(model, phys) is None
                    or _lookup_state(model, phys) not in H.expanded
                ]
                if missing:
                    report.reject(
                        f"claimed expanded physical keys not reconstructed: {missing!r}"
                    )
                    return
            except Exception as exc:  # noqa: BLE001
                report.reject(f"materialization rebuild failed: {exc!r}")
                return

            for state, row in H.expanded.items():
                live_succ = {
                    (s.arc_id, _physical_key(model, s.target), s.samples)
                    for s in model.successors(state)
                }
                got_succ = {
                    (s.arc_id, _physical_key(model, s.target), s.samples)
                    for s in row.successors
                }
                if live_succ != got_succ:
                    report.reject(
                        f"incomplete successor coverage at {_physical_key(model, state)}"
                    )
                if row.terminals != model.terminals(state):
                    report.reject(
                        f"incomplete terminal coverage at {_physical_key(model, state)}"
                    )
            report.checks["coverage_ok"] = not any(
                "incomplete" in e or "reconstructed" in e for e in report.errors
            )

            for state in H.frontier:
                sites = optimistic_sites_at(model, state, policy)
                if policy == "baseline" and sites != model.site_inventory:
                    report.reject(
                        f"baseline frontier site set mismatch at {_physical_key(model, state)}"
                    )
                if not sites.issubset(model.site_inventory):
                    report.reject(
                        f"frontier sites outside inventory at {_physical_key(model, state)}"
                    )
            report.checks["frontier_ok"] = not any("frontier" in e for e in report.errors)

            lower_rows = compute_lower_rows(H, bound_policy=policy)
            upper_rows = compute_upper_rows(H)
            L_site = per_site_lower_at(lower_rows, source)
            U_site = per_site_upper_at(upper_rows, source)
            recomputed_ranks = build_rank_intervals(
                L_site, U_site, request.k, epsilon_ticks=request.epsilon_ticks
            )

    claimed_ranks = claim.get("ranks") or []
    if not isinstance(claimed_ranks, list):
        report.reject("ranks must be a list")
        claimed_ranks = []
    if status not in {"INVALID_BATTERY", "INVALID_REQUEST"}:
        if len(claimed_ranks) != request.k:
            report.reject("rank vector length mismatch")
        expected_ids = list(range(1, request.k + 1))
        got_ids = []
        for claimed in claimed_ranks:
            if not isinstance(claimed, dict):
                report.reject("malformed rank entry")
                continue
            rid = claimed.get("rank")
            if rid is None:
                report.reject("rank entry missing rank index")
                continue
            got_ids.append(int(rid))
        if got_ids and got_ids != expected_ids[: len(got_ids)]:
            if sorted(got_ids) != expected_ids or len(got_ids) != len(set(got_ids)):
                report.reject("rank indices must be the complete ordered 1..k")
        reserve, cap = model.reserve_wh, model.capacity_wh
        for claimed in claimed_ranks:
            if not isinstance(claimed, dict):
                continue
            lo, up = claimed.get("lower"), claimed.get("upper")
            if not _ext_le(lo, up):
                report.reject(
                    f"rank {claimed.get('rank')}: L ≰ U in extended order "
                    f"(L={lo}, U={up})"
                )
            for tag, val in (("lower", lo), ("upper", up)):
                if val is not None:
                    if type(val) is not int:
                        report.reject(f"rank {claimed.get('rank')} {tag} not an int")
                    elif not reserve <= val <= cap:
                        report.reject(
                            f"rank {claimed.get('rank')} {tag}={val} outside "
                            f"[{reserve}, {cap}]"
                        )

        if recomputed_ranks is not None and len(claimed_ranks) == len(recomputed_ranks):
            for claimed, fresh in zip(claimed_ranks, recomputed_ranks):
                if int(claimed.get("rank", -1)) != fresh.rank:
                    report.reject(f"rank index {claimed.get('rank')} not in order")
                if claimed.get("lower") != fresh.lower or claimed.get("upper") != fresh.upper:
                    report.reject(
                        f"claimed rank {claimed.get('rank')} bounds disagree with "
                        f"independent rebuild "
                        f"(claimed L/U={claimed.get('lower')}/{claimed.get('upper')}, "
                        f"fresh={fresh.lower}/{fresh.upper})"
                    )
                fresh_exact = (
                    (fresh.lower is not None and fresh.upper is not None and fresh.lower == fresh.upper)
                    or (fresh.lower is None and fresh.upper is None)
                )
                if bool(claimed.get("exact")) and not fresh_exact:
                    report.reject(f"false exact flag at rank {fresh.rank}")
                if claimed.get("tolerance_met"):
                    if fresh.lower is None or fresh.upper is None:
                        report.reject(f"tolerance_met with missing bound at rank {fresh.rank}")
                    elif (fresh.upper - fresh.lower) > request.epsilon_ticks:
                        report.reject(f"false tolerance_met at rank {fresh.rank}")

    # --- witnesses: signed-sample replay on H (no global forward search) ---
    seen_sites = set()
    wit_list = []
    for wit in claim.get("witnesses") or []:
        if not isinstance(wit, dict):
            report.reject("malformed witness")
            continue
        site = int(wit["site"])
        thr = int(wit["threshold_wh"])
        arcs = list(wit.get("arc_ids") or [])
        kind = wit.get("witness_kind", "feasible_upper")
        if kind not in {"feasible_upper", "exact_minimal"}:
            report.reject(f"unknown witness_kind {kind!r}")
        if site in seen_sites:
            report.reject(f"duplicate witness site {site}")
        seen_sites.add(site)
        wit_list.append(wit)
        if H is None:
            report.reject("witness present without reconstructed materialization")
            continue
        try:
            replay = replay_materialized(H, source, thr, arcs)
        except Exception as exc:  # noqa: BLE001
            report.reject(f"witness replay failed for site {site}: {exc!r}")
            continue
        term = replay["terminal_state"]
        term_phys = _as_phys(wit.get("terminal_physical_key"))
        if term_phys is not None and _physical_key(model, term) != term_phys:
            report.reject(f"witness terminal_physical_key mismatch for site {site}")
        if site not in model.terminals(term):
            report.reject(f"witness for site {site} ends at ineligible terminal")
        claimed_term = wit.get("terminal_state")
        if claimed_term is not None and term_phys is None:
            # Integer terminal IDs are portable only on complete explicit graphs.
            if getattr(model, "states_complete", False) and int(claimed_term) != int(term):
                report.reject(f"witness terminal_state mismatch for site {site}")
        if not model.reserve_wh <= thr <= model.capacity_wh:
            report.reject(f"witness threshold for site {site} outside resource domain")
        if kind == "exact_minimal" and thr > model.reserve_wh:
            # Path-level minimality: same arc sequence fails at τ-1 (Service A).
            try:
                replay_materialized(H, source, thr - 1, arcs)
                report.reject(
                    f"exact_minimal witness for site {site} still feasible at τ-1"
                )
            except (ValueError, KeyError):
                pass
    report.checks["witnesses_ok"] = not any("witness" in e for e in report.errors)
    report.forward_searches = 0
    report.checks["forward_searches"] = 0

    ranks_for_status = recomputed_ranks
    policy_w = WITNESS_POLICY.get(status, "present_only")

    def _finite_uppers(seq):
        return [r.upper for r in seq if r.upper is not None]

    if policy_w == "all_finite_uppers_exact" and ranks_for_status is not None:
        required = _finite_uppers(ranks_for_status)
        ok, tau = _match_distinct_thresholds(required, wit_list)
        if not ok:
            report.reject(
                f"missing distinct-site witness for finite upper threshold {tau}"
            )
        for r in ranks_for_status:
            if r.upper is not None and (r.lower != r.upper or r.lower is None):
                report.reject(f"EXACT rank {r.rank} is not L=U finite")
    elif policy_w == "finite_prefix_exact" and ranks_for_status is not None:
        last = ranks_for_status[-1]
        if last.lower is not None or last.upper is not None:
            report.reject(
                "INSUFFICIENT_SITES requires certified missing kth rank (L=U=∞); "
                "finite L with missing U does not prove unreachability"
            )
        prefix = []
        for r in ranks_for_status:
            missing = r.lower is None and r.upper is None
            exact_fin = r.lower is not None and r.upper is not None and r.lower == r.upper
            if missing:
                continue
            if not exact_fin:
                report.reject(
                    f"INSUFFICIENT_SITES rank {r.rank} is neither exact finite "
                    f"nor certified missing (L={r.lower}, U={r.upper})"
                )
            else:
                prefix.append(r)
        ok, tau = _match_distinct_thresholds([r.upper for r in prefix], wit_list)
        if not ok:
            report.reject(
                f"INSUFFICIENT_SITES missing distinct-site prefix witness for {tau}"
            )
    elif policy_w == "all_finite_uppers_feasible" and ranks_for_status is not None:
        required = _finite_uppers(ranks_for_status)
        ok, tau = _match_distinct_thresholds(required, wit_list)
        if not ok:
            report.reject(
                f"missing distinct-site feasible witness for finite upper {tau}"
            )

    # --- status semantics from independent rebuild ---
    if status == "EXACT":
        if ranks_for_status is None:
            report.reject("EXACT without materialization for independent rebuild")
        else:
            if any(r.lower is None or r.upper is None or r.lower != r.upper for r in ranks_for_status):
                report.reject("EXACT status but independent ranks are not all L=U finite")
    if status == "TOLERANCE_MET":
        if ranks_for_status is None:
            report.reject("TOLERANCE_MET without materialization")
        else:
            for fresh in ranks_for_status:
                if fresh.lower is None and fresh.upper is None:
                    continue
                if fresh.lower is None or fresh.upper is None:
                    report.reject(f"TOLERANCE_MET missing bound at rank {fresh.rank}")
                elif (fresh.upper - fresh.lower) > request.epsilon_ticks:
                    report.reject(f"TOLERANCE_MET gap exceeds epsilon at rank {fresh.rank}")
    if status == "INSUFFICIENT_SITES":
        if request.mode.value != "exact":
            report.reject("INSUFFICIENT_SITES is an exact-service status")
        if ranks_for_status is None:
            report.reject("INSUFFICIENT_SITES without materialization")
        else:
            finite = sum(1 for r in ranks_for_status if r.lower is not None)
            if finite >= request.k:
                report.reject("INSUFFICIENT_SITES but independent rebuild has k finite ranks")
    if status == "CERTIFIED_UNREACHABLE":
        if ranks_for_status is None:
            report.reject("CERTIFIED_UNREACHABLE without materialization")
        else:
            if any(r.lower is not None or r.upper is not None for r in ranks_for_status):
                report.reject(
                    "CERTIFIED_UNREACHABLE but independent rebuild has finite ranks"
                )

    if request.mode.value == "known_charge":
        req_b = request.starting_charge
        req_j = request.j if request.j is not None else request.k
        kc = claim.get("known_charge") or {}
        if kc.get("battery_wh") is not None and int(kc["battery_wh"]) != int(req_b):
            report.reject("known_charge battery differs from request.starting_charge")
        if kc.get("j") is not None and int(kc["j"]) != int(req_j):
            report.reject("known_charge j differs from request")

    if status == "CERTIFIED_FEASIBLE":
        kc = claim.get("known_charge") or {}
        b = kc.get("battery_wh", request.starting_charge)
        j = kc.get("j", request.j or request.k)
        if b is None or j is None:
            report.reject("CERTIFIED_FEASIBLE missing battery/j")
        elif ranks_for_status is None or not (0 <= int(j) - 1 < len(ranks_for_status)):
            report.reject("CERTIFIED_FEASIBLE missing independent rank evidence")
        else:
            up = ranks_for_status[int(j) - 1].upper
            if up is None or not (int(b) >= int(up)):
                report.reject(
                    "false CERTIFIED_FEASIBLE: independent U_j not ≤ battery "
                    f"(b={b}, U_j={up})"
                )
            feasible = [w for w in wit_list if int(w["threshold_wh"]) <= int(b)]
            if len({int(w["site"]) for w in feasible}) < int(j):
                report.reject(
                    f"CERTIFIED_FEASIBLE missing {j} distinct feasible witnesses at b={b}"
                )
    if status == "CERTIFIED_INSUFFICIENT":
        kc = claim.get("known_charge") or {}
        b = kc.get("battery_wh", request.starting_charge)
        j = kc.get("j", request.j or request.k)
        if b is None or j is None:
            report.reject("CERTIFIED_INSUFFICIENT missing battery/j")
        elif ranks_for_status is None or not (0 <= int(j) - 1 < len(ranks_for_status)):
            report.reject("CERTIFIED_INSUFFICIENT missing independent rank evidence")
        else:
            lo = ranks_for_status[int(j) - 1].lower
            up = ranks_for_status[int(j) - 1].upper
            if lo is None and up is None:
                pass
            elif lo is None:
                report.reject(
                    "CERTIFIED_INSUFFICIENT with infinite/omitted L_j "
                    "while U_j is finite (cannot certify)"
                )
            elif not (int(b) < int(lo)):
                report.reject(
                    "CERTIFIED_INSUFFICIENT without b < independent L_j "
                    f"(b={b}, L_j={lo})"
                )
    if status == "INVALID_BATTERY":
        b = request.starting_charge
        if b is not None and model.reserve_wh <= int(b) <= model.capacity_wh:
            report.reject("INVALID_BATTERY but starting_charge is in [reserve, capacity]")
    if status == "INVALID_REQUEST":
        report.reject("INVALID_REQUEST is not supported by this reconstructed evidence")

    if ranks_for_status is not None and status in {"UNRESOLVED", "RESOURCE_LIMIT"}:
        mode = request.mode.value
        complete = False
        if mode == "exact":
            complete = exact_service_complete(ranks_for_status, request.k)
        elif mode == "tolerance":
            complete = tolerance_service_complete(ranks_for_status, request.k)
        elif mode == "known_charge":
            b = request.starting_charge
            j = request.j if request.j is not None else request.k
            if b is not None:
                kd = known_charge_decision(
                    ranks_for_status, int(b), int(j), model.reserve_wh, model.capacity_wh
                )
                complete = kd["status"] in {
                    "CERTIFIED_FEASIBLE", "CERTIFIED_INSUFFICIENT", "INVALID_BATTERY",
                }
        if complete:
            report.reject(
                f"{status} but independently rebuilt evidence already completes the service"
            )

    report.checks["status_evidence_ok"] = not any(
        x in e
        for e in report.errors
        for x in (
            "EXACT status",
            "TOLERANCE_MET",
            "INSUFFICIENT_SITES",
            "CERTIFIED_",
            "false",
            "missing distinct-site",
        )
    )

    if verification == VERIFICATION_ORACLE:
        if graph is None:
            report.reject("oracle verification requires an explicit Graph")
            return
        oracle_started = perf_counter_ns()
        report.used_full_direct = True
        direct = full_direct(graph)[source]
        R_values = sorted(direct.values())
        while len(R_values) < request.k:
            R_values.append(INF)
        R_values = R_values[: request.k]
        ranks = claim.get("ranks") or []
        for claimed in ranks:
            if not isinstance(claimed, dict) or claimed.get("rank") is None:
                continue
            j = int(claimed["rank"]) - 1
            if not 0 <= j < request.k:
                continue
            lo, up, r = claimed.get("lower"), claimed.get("upper"), R_values[j]
            if r is not None and lo is None:
                report.reject(
                    f"unsound infinite/omitted lower at rank {j + 1} while R*={r} is finite"
                )
            if lo is not None and r is not None and lo > r:
                report.reject(f"unsound lower at rank {j + 1}: L={lo} > R*={r}")
            if up is not None and (r is None or r > up):
                report.reject(f"unsound upper at rank {j + 1}: U={up} vs R*={r}")
        if status == "EXACT":
            for claimed, r in zip(ranks, R_values):
                if claimed.get("lower") != r or claimed.get("upper") != r:
                    report.reject("EXACT status but ranks disagree with full_direct")
                    break
        if status == "INSUFFICIENT_SITES":
            finite_true = sum(1 for r in R_values if r is not None)
            if finite_true >= request.k:
                report.reject("oracle: INSUFFICIENT_SITES but reference has k finite sites")
        if status == "CERTIFIED_UNREACHABLE":
            if any(r is not None for r in R_values):
                report.reject("oracle: CERTIFIED_UNREACHABLE but reference has finite sites")
        if status == "CERTIFIED_FEASIBLE":
            kc = claim.get("known_charge") or {}
            b = kc.get("battery_wh", request.starting_charge)
            j = kc.get("j", request.j or request.k)
            if b is not None and j is not None:
                report.forward_searches += 1
                reachable = reachable_forward(graph, source, int(b))
                if len(reachable) < int(j):
                    report.reject("oracle: false CERTIFIED_FEASIBLE known-charge claim")
        if status == "CERTIFIED_INSUFFICIENT":
            kc = claim.get("known_charge") or {}
            b = kc.get("battery_wh", request.starting_charge)
            j = kc.get("j", request.j or request.k)
            if b is not None and j is not None:
                report.forward_searches += 1
                reachable = reachable_forward(graph, source, int(b))
                if len(reachable) >= int(j):
                    report.reject("oracle: false CERTIFIED_INSUFFICIENT known-charge claim")
        report.oracle_ms = round(_ms(oracle_started), 6)
        report.checker_ms = round(report.checker_ms + report.oracle_ms, 6)
        report.checks["oracle_ok"] = not any(
            "unsound" in e or "full_direct" in e or e.startswith("oracle:")
            for e in report.errors
        )
        report.checks["forward_searches"] = report.forward_searches


def oracle_crosscheck_certificate(graph, certificate: dict) -> CheckReport:
    """Evidence verification plus exhaustive ``full_direct`` sandwich."""
    return check_certificate(graph, certificate, verification=VERIFICATION_ORACLE)


def check_result(graph, request, result, *, verification: str = VERIFICATION_EVIDENCE) -> CheckReport:
    from dart_ev.certified.certificate_format import build_certificate

    cert = build_certificate(graph, request, result)
    return check_certificate(graph, cert, verification=verification)
