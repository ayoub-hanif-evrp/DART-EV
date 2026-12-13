"""Independent certificate checker (STEP 08 / 14R-D).

Separates:

* ``verification="evidence"`` (default) — scalable certificate verification from
  materialization coverage, admissible frontier bounds, independent L/U rebuild,
  and witness replay. Does **not** call ``full_direct``.
* ``verification="oracle"`` — evidence checks plus exhaustive ``full_direct`` /
  forward sandwich (development / research oracle on tractable graphs).

Shared TCB (see ``proofs/certificate_checker.md``): Graph successor generator,
``Inverse`` / ``replay_arcs``, bound lemmas, and this checker. Solver Index rows
are not trusted.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.certified.certificate_format import CERTIFICATE_FORMAT, request_from_dict
from dart_ev.certified.identity import compute_request_digest
from dart_ev.certified.frontier_bounds import compute_lower_rows, per_site_lower_at
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.rank_certificates import build_rank_intervals
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.resource_envelopes import BOUND_POLICIES, optimistic_sites_at
from dart_ev.certified.witness_bounds import compute_upper_rows, per_site_upper_at
from dart_ev.incremental.energy import INF
from dart_ev.incremental.forward_oracle import reachable_forward
from dart_ev.incremental.forward_search import replay_arcs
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
            "checks": dict(self.checks),
        }


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def _rebuild_materialization(model, source, expanded_ids):
    """Rebuild H by expanding claimed states in layer order."""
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


def _finite(v):
    return v is not None and v is not INF


def check_certificate(
    graph,
    certificate: dict,
    *,
    verification: str = VERIFICATION_EVIDENCE,
) -> CheckReport:
    """Independently validate a ``dart-ev-cert-v1`` certificate against ``graph``.

    Default ``verification="evidence"`` never calls ``full_direct``. Use
    ``verification="oracle"`` (or :func:`oracle_crosscheck_certificate`) for the
    exhaustive development sandwich on tractable instances.
    """
    if verification not in VERIFICATION_MODES:
        raise ValueError(f"unknown verification mode {verification!r}")

    started = perf_counter_ns()
    report = CheckReport(accepted=True, verification=verification)

    if not isinstance(certificate, dict):
        report.reject("certificate is not an object")
        report.checker_ms = _ms(started)
        return report
    if certificate.get("format") != CERTIFICATE_FORMAT:
        report.reject(f"unknown certificate format {certificate.get('format')}")
        report.checker_ms = _ms(started)
        return report

    try:
        request = request_from_dict(certificate["request"])
    except Exception as exc:  # noqa: BLE001
        report.reject(f"invalid request block: {exc!r}")
        report.checker_ms = _ms(started)
        return report

    if request.k < 1:
        report.reject("invalid request: k < 1")
    if not (0 <= int(request.source) < len(graph.states)):
        report.reject("invalid request: source state id out of range")
    if request.mode.value == "known_charge" and request.starting_charge is None:
        report.reject("invalid request: known_charge requires starting_charge")
    if request.epsilon_ticks < 0:
        report.reject("invalid request: negative epsilon_ticks")

    claim = certificate.get("claim") or {}
    mat = certificate.get("materialization") or {}
    model = GraphReferenceModel(graph)

    # --- digests / revision (recomputed, not trusted) ---
    live_digest = model.digest()
    if certificate.get("model_digest") != live_digest:
        report.reject("model_digest does not match live graph")
    if certificate.get("model_revision") != model.revision:
        report.reject("model_revision does not match live graph.revision")
    if certificate.get("reference_step_s") != graph.grid.step_s:
        report.reject("reference_step_s mismatch")
    if certificate.get("units") != request.units:
        report.reject("units mismatch between certificate and request")
    live_request_digest = compute_request_digest(request, live_digest)
    if certificate.get("request_digest") != live_request_digest:
        report.reject("request_digest does not match live request + model")
    if claim.get("k") != request.k:
        report.reject("claim.k does not match request.k")
    if claim.get("mode") != request.mode.value:
        report.reject("claim.mode does not match request.mode")
    report.checks["digest_ok"] = report.accepted and not any(
        "digest" in e for e in report.errors
    )

    policy = mat.get("bound_policy", request.bound_policy)
    if policy not in BOUND_POLICIES:
        report.reject(f"unknown bound_policy {policy}")

    expanded_ids = [int(s) for s in mat.get("expanded_states", [])]
    if not expanded_ids and claim.get("status") not in {"INVALID_BATTERY"}:
        report.reject("materialization.expanded_states missing")

    # --- rebuild H and verify expanded-row coverage ---
    H = None
    recomputed_ranks = None
    if expanded_ids:
        try:
            H = _rebuild_materialization(model, request.source, expanded_ids)
        except Exception as exc:  # noqa: BLE001
            report.reject(f"materialization rebuild failed: {exc!r}")
            report.checker_ms = _ms(started)
            return report
        if set(expanded_ids) - set(H.expanded):
            report.reject("claimed expanded states not reconstructed")
        for state, row in H.expanded.items():
            live_succ = {
                (s.arc_id, s.target, s.samples) for s in model.successors(state)
            }
            got_succ = {(s.arc_id, s.target, s.samples) for s in row.successors}
            if live_succ != got_succ:
                report.reject(f"incomplete successor coverage at state {state}")
            if row.terminals != model.terminals(state):
                report.reject(f"incomplete terminal coverage at state {state}")
        report.checks["coverage_ok"] = not any(
            "incomplete" in e or "reconstructed" in e for e in report.errors
        )

        for state in H.frontier:
            sites = optimistic_sites_at(model, state, policy)
            if policy == "baseline" and sites != model.site_inventory:
                report.reject(f"baseline frontier site set mismatch at {state}")
            if not sites.issubset(model.site_inventory):
                report.reject(f"frontier sites outside inventory at {state}")
        report.checks["frontier_ok"] = not any("frontier" in e for e in report.errors)

        lower_rows = compute_lower_rows(H, bound_policy=policy)
        upper_rows = compute_upper_rows(H)
        L_site = per_site_lower_at(lower_rows, request.source)
        U_site = per_site_upper_at(upper_rows, request.source)
        recomputed_ranks = build_rank_intervals(
            L_site, U_site, request.k, epsilon_ticks=request.epsilon_ticks
        )
        claimed_ranks = claim.get("ranks") or []
        if len(claimed_ranks) != request.k:
            report.reject("rank vector length mismatch")
        rank_ids = []
        for claimed in claimed_ranks:
            rid = claimed.get("rank")
            if rid is None:
                report.reject("rank entry missing rank index")
                continue
            if rid in rank_ids:
                report.reject(f"duplicate rank index {rid}")
            rank_ids.append(rid)
            if not 1 <= int(rid) <= request.k:
                report.reject(f"rank index out of range: {rid}")
        if (
            recomputed_ranks is not None
            and rank_ids
            and len(rank_ids) == len(claimed_ranks)
            and len(claimed_ranks) == len(recomputed_ranks)
        ):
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
                # Flag honesty vs independently rebuilt intervals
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
        report.checks["rank_rebuild_ok"] = not any(
            "disagree" in e or "false exact" in e or "tolerance_met" in e or "rank" in e
            for e in report.errors
        )

    # --- witnesses: independent replay ---
    seen_sites = set()
    wit_by_site = {}
    for wit in claim.get("witnesses") or []:
        site = int(wit["site"])
        thr = int(wit["threshold_wh"])
        arcs = list(wit["arc_ids"])
        kind = wit.get("witness_kind", "feasible_upper")
        if kind not in {"feasible_upper", "exact_minimal"}:
            report.reject(f"unknown witness_kind {kind!r}")
        if site in seen_sites:
            report.reject(f"duplicate witness site {site}")
        seen_sites.add(site)
        wit_by_site[site] = wit
        try:
            replay = replay_arcs(graph, request.source, thr, arcs)
        except Exception as exc:  # noqa: BLE001
            report.reject(f"witness replay failed for site {site}: {exc!r}")
            continue
        if site not in graph.terminals[replay["terminal_state"]]:
            report.reject(f"witness for site {site} ends at ineligible terminal")
        if wit.get("terminal_state") != replay["terminal_state"]:
            report.reject(f"witness terminal_state mismatch for site {site}")
        # Minimality / feasibility: per-threshold forward (not full_direct)
        if thr > graph.grid.reserve_wh:
            below = reachable_forward(graph, request.source, thr - 1)
            if site in below:
                report.reject(f"witness threshold not minimal for site {site}")
        at = reachable_forward(graph, request.source, thr)
        if site not in at:
            report.reject(f"witness threshold not feasible for site {site}")
    report.checks["witnesses_ok"] = not any("witness" in e for e in report.errors)

    status = claim.get("status")
    ranks = claim.get("ranks") or []

    # Finite upper ranks under EXACT / TOLERANCE require matching witnesses
    if status in {"EXACT", "TOLERANCE_MET"} and recomputed_ranks is not None:
        for fresh in recomputed_ranks:
            if fresh.upper is not None:
                if not any(
                    int(w["threshold_wh"]) == int(fresh.upper)
                    for w in (claim.get("witnesses") or [])
                ):
                    report.reject(
                        f"missing witness for finite upper at rank {fresh.rank} "
                        f"(U={fresh.upper})"
                    )

    # --- status semantics from evidence (no full_direct) ---
    if status == "EXACT":
        if recomputed_ranks is None:
            report.reject("EXACT without materialization for independent rebuild")
        else:
            for fresh in recomputed_ranks:
                if fresh.lower != fresh.upper:
                    report.reject(
                        f"EXACT status but independent L≠U at rank {fresh.rank}"
                    )
    if status == "TOLERANCE_MET":
        if recomputed_ranks is None:
            report.reject("TOLERANCE_MET without materialization")
        else:
            for fresh in recomputed_ranks:
                if fresh.lower is None or fresh.upper is None:
                    report.reject(f"TOLERANCE_MET missing bound at rank {fresh.rank}")
                elif (fresh.upper - fresh.lower) > request.epsilon_ticks:
                    report.reject(f"TOLERANCE_MET gap exceeds epsilon at rank {fresh.rank}")
    if status == "INSUFFICIENT_SITES":
        if recomputed_ranks is None:
            report.reject("INSUFFICIENT_SITES without materialization")
        else:
            finite_u = sum(1 for r in recomputed_ranks if r.upper is not None)
            if finite_u >= request.k:
                report.reject(
                    "INSUFFICIENT_SITES but independent rebuild has k finite uppers"
                )
    if status == "CERTIFIED_UNREACHABLE":
        if recomputed_ranks is None:
            report.reject("CERTIFIED_UNREACHABLE without materialization")
        else:
            if any(r.lower is not None or r.upper is not None for r in recomputed_ranks):
                report.reject(
                    "CERTIFIED_UNREACHABLE but independent rebuild has finite ranks"
                )
    if status == "RESOURCE_LIMIT":
        # Must not imply unreachability; evidence rebuild already checked.
        pass

    if request.mode.value == "known_charge":
        req_b, req_j = request.starting_charge, request.j if request.j is not None else request.k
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
        elif recomputed_ranks is None or not (0 <= int(j) - 1 < len(recomputed_ranks)):
            report.reject("CERTIFIED_FEASIBLE missing independent rank evidence")
        else:
            up = recomputed_ranks[int(j) - 1].upper
            if up is None or not (int(b) >= int(up)):
                report.reject(
                    "false CERTIFIED_FEASIBLE: independent U_j not ≤ battery "
                    f"(b={b}, U_j={up})"
                )
    if status == "CERTIFIED_INSUFFICIENT":
        kc = claim.get("known_charge") or {}
        b = kc.get("battery_wh", request.starting_charge)
        j = kc.get("j", request.j or request.k)
        if b is None or j is None:
            report.reject("CERTIFIED_INSUFFICIENT missing battery/j")
        elif recomputed_ranks is None or not (0 <= int(j) - 1 < len(recomputed_ranks)):
            report.reject("CERTIFIED_INSUFFICIENT missing independent rank evidence")
        else:
            lo = recomputed_ranks[int(j) - 1].lower
            up = recomputed_ranks[int(j) - 1].upper
            if lo is None and up is None:
                # Rank missing (L=U=∞): certified unreachable at that rank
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

    report.checks["status_evidence_ok"] = not any(
        x in e
        for e in report.errors
        for x in (
            "EXACT status",
            "TOLERANCE_MET",
            "INSUFFICIENT_SITES",
            "CERTIFIED_",
            "false",
            "missing witness",
        )
    )

    evidence_ms = _ms(started)
    report.checker_ms = round(evidence_ms, 6)

    # --- optional exhaustive oracle sandwich (tractable graphs) ---
    if verification == VERIFICATION_ORACLE:
        oracle_started = perf_counter_ns()
        report.used_full_direct = True
        direct = full_direct(graph)[request.source]
        R_values = sorted(direct.values())
        while len(R_values) < request.k:
            R_values.append(INF)
        R_values = R_values[: request.k]

        for claimed in ranks:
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
            if claimed.get("exact"):
                if not (
                    (lo is not None and up is not None and lo == up == r)
                    or (lo is None and up is None and r is None)
                ):
                    report.reject(f"oracle: false exact flag at rank {j + 1}")
            if claimed.get("tolerance_met"):
                if lo is None or up is None:
                    report.reject(f"oracle: tolerance_met with missing bound at rank {j + 1}")
                elif (up - lo) > request.epsilon_ticks:
                    report.reject(f"oracle: false tolerance_met at rank {j + 1}")
                elif r is not None and not (lo <= r <= up):
                    report.reject(f"oracle: tolerance interval misses R* at rank {j + 1}")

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
                reachable = reachable_forward(graph, request.source, int(b))
                if len(reachable) < int(j):
                    report.reject("oracle: false CERTIFIED_FEASIBLE known-charge claim")
        if status == "CERTIFIED_INSUFFICIENT":
            kc = claim.get("known_charge") or {}
            b = kc.get("battery_wh", request.starting_charge)
            j = kc.get("j", request.j or request.k)
            if b is not None and j is not None:
                reachable = reachable_forward(graph, request.source, int(b))
                if len(reachable) >= int(j):
                    report.reject("oracle: false CERTIFIED_INSUFFICIENT known-charge claim")

        report.oracle_ms = round(_ms(oracle_started), 6)
        report.checker_ms = round(evidence_ms + report.oracle_ms, 6)
        report.checks["oracle_ok"] = not any(
            "unsound" in e or "full_direct" in e or e.startswith("oracle:")
            for e in report.errors
        )

    report.accepted = len(report.errors) == 0
    return report


def oracle_crosscheck_certificate(graph, certificate: dict) -> CheckReport:
    """Evidence verification plus exhaustive ``full_direct`` sandwich."""
    return check_certificate(graph, certificate, verification=VERIFICATION_ORACLE)


def check_result(graph, request, result, *, verification: str = VERIFICATION_EVIDENCE) -> CheckReport:
    """Build a certificate from a live result and check it."""
    from dart_ev.certified.certificate_format import build_certificate

    cert = build_certificate(graph, request, result)
    return check_certificate(graph, cert, verification=verification)
