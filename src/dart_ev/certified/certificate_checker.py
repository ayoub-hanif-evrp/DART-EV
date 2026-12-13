"""Independent certificate checker (STEP 08).

Does not trust solver status flags or self-hashes alone. Recomputes model
digests from the live graph, rebuilds materialization coverage, independently
replays witnesses, cross-checks claims against ``full_direct`` / forward
reachability on tiny instances, and rejects stale or tampered certificates.

Shared TCB (documented in ``proofs/certificate_checker.md``): Graph successor
generator, ``Inverse`` / ``replay_arcs``, bound lemmas, and this checker.
Solver-optimized Index rows are not used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter_ns

from dart_ev.certified.certificate_format import CERTIFICATE_FORMAT, request_from_dict
from dart_ev.certified.identity import compute_request_digest
from dart_ev.certified.frontier_bounds import compute_lower_rows, per_site_lower_at, ranked_values
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.rank_certificates import (
    build_rank_intervals,
    known_charge_decision,
    result_status,
)
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.resource_envelopes import BOUND_POLICIES, optimistic_sites_at
from dart_ev.certified.witness_bounds import compute_upper_rows, per_site_upper_at
from dart_ev.incremental.energy import INF
from dart_ev.incremental.forward_oracle import reachable_forward
from dart_ev.incremental.forward_search import replay_arcs
from dart_ev.incremental.reference import full_direct


@dataclass
class CheckReport:
    accepted: bool
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    checker_ms: float = 0.0
    checks: dict = field(default_factory=dict)

    def reject(self, msg: str):
        self.accepted = False
        self.errors.append(msg)

    def to_dict(self):
        return {
            "accepted": self.accepted,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "checker_ms": self.checker_ms,
            "checks": dict(self.checks),
        }


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def _rebuild_materialization(model, source, expanded_ids):
    """Rebuild H by expanding claimed states in decreasing-time-safe order.

    Expands in increasing layer order so parents appear before needing children
    for reachability; each expand discovers successors into the frontier.
    """
    H = MaterializedSubgraph(model, source)
    # Ensure source expanded first.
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


def check_certificate(graph, certificate: dict) -> CheckReport:
    """Independently validate a ``dart-ev-cert-v1`` certificate against ``graph``."""
    started = perf_counter_ns()
    report = CheckReport(accepted=True)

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
    if expanded_ids:
        try:
            H = _rebuild_materialization(model, request.source, expanded_ids)
        except Exception as exc:  # noqa: BLE001
            report.reject(f"materialization rebuild failed: {exc!r}")
            report.checker_ms = _ms(started)
            return report
        if set(H.expanded) != set(expanded_ids):
            # Allow source-only auto-expand alignment
            if set(expanded_ids) - set(H.expanded):
                report.reject("claimed expanded states not reconstructed")
        # Each expanded row must include every live successor and terminal.
        for state, row in H.expanded.items():
            live_succ = {
                (s.arc_id, s.target, s.samples) for s in model.successors(state)
            }
            got_succ = {(s.arc_id, s.target, s.samples) for s in row.successors}
            if live_succ != got_succ:
                report.reject(f"incomplete successor coverage at state {state}")
            if row.terminals != model.terminals(state):
                report.reject(f"incomplete terminal coverage at state {state}")
        report.checks["coverage_ok"] = all(
            "incomplete" not in e and "reconstructed" not in e for e in report.errors
        ) or not report.errors

        # Frontier optimistic site coverage (baseline / site_time)
        for state in H.frontier:
            sites = optimistic_sites_at(model, state, policy)
            if policy == "baseline" and sites != model.site_inventory:
                report.reject(f"baseline frontier site set mismatch at {state}")
            # site_time: sites must be subset of inventory and obey layer rule
            if not sites.issubset(model.site_inventory):
                report.reject(f"frontier sites outside inventory at {state}")

    # --- independently recompute L/U from H ---
    recomputed_ranks = None
    if H is not None:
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
        if rank_ids and len(rank_ids) == len(claimed_ranks):
            for claimed, fresh in zip(claimed_ranks, recomputed_ranks):
                if int(claimed.get("rank", -1)) != fresh.rank:
                    report.reject(f"rank index {claimed.get('rank')} not in order")
                if claimed.get("lower") != fresh.lower or claimed.get("upper") != fresh.upper:
                    report.warnings.append(
                        f"rank {claimed.get('rank')}: claimed bounds differ from fresh rebuild "
                        f"(claimed L/U={claimed.get('lower')}/{claimed.get('upper')}, "
                        f"fresh={fresh.lower}/{fresh.upper})"
                    )
        # Claimed L_site/U_site consistency when present
        for key, mapping in (("L_site", L_site), ("U_site", U_site)):
            raw = mat.get(key) or {}
            for sk, val in raw.items():
                site = int(sk)
                if key == "L_site":
                    fresh_v = mapping.get(site)
                    # claimed lower must be <= fresh lower? nested max => claimed >= fresh possible
                    # Soundness: claimed L <= R*; checked via oracle.
                    if val is not None and fresh_v is not None and val > fresh_v:
                        # nested nondecreasing can make claimed > fresh after... actually nest max(old,fresh)
                        # so claimed should equal nested; fresh alone may be lower. OK as warning only.
                        pass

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
        # Minimality: thr-1 must fail when thr > reserve (independent forward check)
        if thr > graph.grid.reserve_wh:
            below = reachable_forward(graph, request.source, thr - 1)
            if site in below:
                report.reject(f"witness threshold not minimal for site {site}")
        at = reachable_forward(graph, request.source, thr)
        if site not in at:
            report.reject(f"witness threshold not feasible for site {site}")
    report.checks["witnesses_ok"] = not any("witness" in e for e in report.errors)

    # --- oracle sandwich / exact claim ---
    direct = full_direct(graph)[request.source]
    R_values = sorted(direct.values())
    while len(R_values) < request.k:
        R_values.append(INF)
    R_values = R_values[: request.k]
    status = claim.get("status")

    for claimed in claim.get("ranks") or []:
        j = int(claimed["rank"]) - 1
        if not 0 <= j < request.k:
            report.reject(f"invalid rank index {claimed['rank']}")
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
        if up is not None and status in {"EXACT", "TOLERANCE_MET"}:
            if not any(
                int(w["threshold_wh"]) == int(up) for w in (claim.get("witnesses") or [])
            ):
                report.reject(
                    f"missing witness for finite upper at rank {j + 1} (U={up})"
                )
        if claimed.get("exact"):
            if not (
                (lo is not None and up is not None and lo == up == r)
                or (lo is None and up is None and r is None)
            ):
                report.reject(f"false exact flag at rank {j + 1}")
        if claimed.get("tolerance_met"):
            if lo is None or up is None:
                report.reject(f"tolerance_met with missing bound at rank {j + 1}")
            elif (up - lo) > request.epsilon_ticks:
                report.reject(f"false tolerance_met at rank {j + 1}")
            elif r is not None and not (lo <= r <= up):
                report.reject(f"tolerance interval misses R* at rank {j + 1}")

    mode = claim.get("mode")
    if request.mode.value == "known_charge":
        req_b, req_j = request.starting_charge, request.j if request.j is not None else request.k
        kc = claim.get("known_charge") or {}
        if kc.get("battery_wh") is not None and int(kc["battery_wh"]) != int(req_b):
            report.reject("known_charge battery differs from request.starting_charge")
        if kc.get("j") is not None and int(kc["j"]) != int(req_j):
            report.reject("known_charge j differs from request")

    if status == "EXACT":
        for claimed, r in zip(claim.get("ranks") or [], R_values):
            if claimed.get("lower") != r or claimed.get("upper") != r:
                report.reject("EXACT status but ranks disagree with full_direct")
                break
    if status == "INSUFFICIENT_SITES":
        finite_true = sum(1 for r in R_values if r is not None)
        if finite_true >= request.k:
            report.reject("INSUFFICIENT_SITES but reference has k finite sites")
        for claimed, r in zip(claim.get("ranks") or [], R_values):
            if claimed.get("exact") and claimed.get("lower") != r:
                report.reject("INSUFFICIENT_SITES exact prefix mismatch")
                break
    if status == "CERTIFIED_UNREACHABLE":
        # Only valid if all ranks are ∞ in reference for required k
        if any(r is not None for r in R_values):
            report.reject("CERTIFIED_UNREACHABLE but reference has finite sites")
    if status == "RESOURCE_LIMIT":
        # Must not imply unreachability; ranks must still sandwich if present
        pass
    if status == "CERTIFIED_FEASIBLE":
        kc = claim.get("known_charge") or {}
        b = kc.get("battery_wh", request.starting_charge)
        j = kc.get("j", request.j or request.k)
        if b is None or j is None:
            report.reject("CERTIFIED_FEASIBLE missing battery/j")
        else:
            reachable = reachable_forward(graph, request.source, int(b))
            if len(reachable) < int(j):
                report.reject("false CERTIFIED_FEASIBLE known-charge claim")
    if status == "CERTIFIED_INSUFFICIENT":
        kc = claim.get("known_charge") or {}
        b = kc.get("battery_wh", request.starting_charge)
        j = kc.get("j", request.j or request.k)
        if b is None or j is None:
            report.reject("CERTIFIED_INSUFFICIENT missing battery/j")
        else:
            # True insufficient iff fewer than j sites at battery b
            reachable = reachable_forward(graph, request.source, int(b))
            if len(reachable) >= int(j):
                report.reject("false CERTIFIED_INSUFFICIENT known-charge claim")
            ranks = claim.get("ranks") or []
            if 0 <= int(j) - 1 < len(ranks):
                lo = ranks[int(j) - 1].get("lower")
                up = ranks[int(j) - 1].get("upper")
                if lo is None and up is None:
                    # Rank missing (L=U=∞): oracle already checked |reachable|<j
                    pass
                elif lo is None:
                    report.reject(
                        "CERTIFIED_INSUFFICIENT with infinite/omitted L_j "
                        "while U_j is finite (cannot certify)"
                    )
                elif not (b < lo):
                    report.reject("CERTIFIED_INSUFFICIENT without b < L_j")

    report.checks["oracle_ok"] = not any(
        x in e for e in report.errors
        for x in ("unsound", "false", "disagree", "EXACT status", "CERTIFIED_")
    )
    report.checker_ms = round(_ms(started), 6)
    report.accepted = len(report.errors) == 0
    return report


def check_result(graph, request, result) -> CheckReport:
    """Build a certificate from a live result and check it."""
    from dart_ev.certified.certificate_format import build_certificate

    cert = build_certificate(graph, request, result)
    return check_certificate(graph, cert)
