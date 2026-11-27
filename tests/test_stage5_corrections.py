"""Stage 5 mandatory technical correction regression tests."""
from __future__ import annotations

import json
import math

import pandas as pd
import pytest

from dart_ev.accessibility.verify import independent_traverse
from dart_ev.network.graph import EdgeMeta, NetworkGraph
from dart_ev.stage4.freeze import unseal_holdouts
from dart_ev.stage5.assignment_map import (
    audit_cardinality,
    build_assignment_table,
    dedupe_executions,
    join_outcomes_to_roles,
    verify_arrival_timing_identity,
    worst_pair_contrast,
)
from dart_ev.stage5.endpoints import (
    adjust_model_estimate_s,
    endpoint_record,
    sumo_route_edges,
)
from dart_ev.stage5.holdout_guard import HoldoutReleaseBlockedError, holdout_release_allowed
from dart_ev.stage5.teleport_audit import (
    audit_tripinfo_row,
    classify_probe_completion,
    parse_summary_teleport_max,
)


def _tiny_graph() -> NetworkGraph:
    import networkx as nx

    edges = {
        "a": EdgeMeta("a", 100.0, 10.0, 10.0, "n0", "n1", []),
        "b": EdgeMeta("b", 100.0, 10.0, 10.0, "n1", "n2", []),
        "c": EdgeMeta("c", 50.0, 10.0, 5.0, "n2", "n3", []),
    }
    g = nx.DiGraph()
    for eid in edges:
        g.add_node(eid)
    g.add_edge("a", "b")
    g.add_edge("b", "c")
    return NetworkGraph(net_path=__file__, nx_digraph=g, edges=edges, bbox=(0, 0, 300, 0))


def _base_assign(**kw) -> dict:
    row = {
        "dest_edge": "dest1",
        "scenario": "normal",
        "departure_s": 1500,
        "policy": "B1",
        "k": 2,
        "role": "primary",
        "site_id": "s1",
        "path_hash": "hash_shared",
        "seed": 20261201,
        "origin_edge": "dest1",
        "edges": "a b c",
    }
    row.update(kw)
    return row


def test_shared_path_different_policies_dedupe_one_execution():
    rows = [
        _base_assign(policy="B1", role="primary", assignment_id="a1"),
        _base_assign(policy="B3", role="primary", assignment_id="a2"),
    ]
    assign = build_assignment_table(rows)
    exec_df, full = dedupe_executions(assign)
    assert len(exec_df) == 1
    assert len(full) == 2
    audit = audit_cardinality(assign)
    assert audit["many_to_one_execution_groups"] == 1
    assert audit["max_assignments_per_execution"] == 2


def test_swapped_roles_same_execution_key():
    rows = [
        _base_assign(policy="B1", role="primary", site_id="s1", assignment_id="a1"),
        _base_assign(policy="B1", role="secondary", site_id="s2", assignment_id="a2", path_hash="hash_other"),
    ]
    rows[0]["path_hash"] = rows[1]["path_hash"] = "same_exec"
    rows[0]["site_id"] = "s1"
    rows[0]["arrival_edge"] = "s1"
    rows[1]["site_id"] = "s2"
    rows[1]["arrival_edge"] = "s2"
    # Different site → different execution keys (distinct trips)
    assign = build_assignment_table(rows)
    exec_df, _ = dedupe_executions(assign)
    assert len(exec_df) == 2

    # Swapped roles on identical physical trip
    rows[0]["site_id"] = rows[1]["site_id"] = "s1"
    rows[0]["arrival_edge"] = rows[1]["arrival_edge"] = "c"
    rows[0]["path_hash"] = rows[1]["path_hash"] = "h"
    assign2 = build_assignment_table(rows)
    exec_df2, full2 = dedupe_executions(assign2)
    assert len(exec_df2) == 1
    roles = set(full2["role"])
    assert roles == {"primary", "secondary"}


def test_missing_secondary_flagged():
    rows = [_base_assign(role="primary", assignment_id="only")]
    assign = build_assignment_table(rows)
    audit = audit_cardinality(assign)
    assert "only" not in str(audit["k2_groups_missing_secondary"])
    assert len(audit["k2_groups_missing_secondary"]) == 1


def test_duplicate_assignment_ids_audited():
    rows = [
        _base_assign(assignment_id="dup"),
        _base_assign(assignment_id="dup", role="secondary", site_id="s2", path_hash="h2"),
    ]
    assign = build_assignment_table(rows)
    audit = audit_cardinality(assign)
    assert audit["duplicate_assignment_ids"] == 1
    assert audit["accounting_complete"] is False


def test_wrong_hash_fails_independent_verify():
    g = _tiny_graph()
    vr = independent_traverse(
        g,
        ["b", "c"],
        origin_edge="a",
        dest_site_edge="c",
        time_of=lambda e: 10.0,
        energy_of=lambda e: 0.0,
        budget_kwh=10.0,
        expected_path_id="wrong_hash",
    )
    assert vr.ok is False
    assert "path_hash_mismatch" in vr.reasons


def test_empty_path_incompatible_endpoints():
    g = _tiny_graph()
    vr = independent_traverse(
        g,
        [],
        origin_edge="a",
        dest_site_edge="c",
        time_of=lambda e: 1.0,
        energy_of=lambda e: 0.0,
        budget_kwh=10.0,
    )
    assert vr.ok is False
    assert "empty_path_but_different_endpoints" in vr.reasons


def test_nonfinite_contrasts_excluded():
    rows = [
        _base_assign(policy="B1", duration_s=100.0),
        _base_assign(policy="B3", duration_s=float("nan"), assignment_id="b3"),
    ]
    assign = build_assignment_table(rows)
    joined = assign.copy()
    cdf = worst_pair_contrast(joined, "duration_s", "B1", "B3")
    assert cdf.empty


def test_incomplete_trip_and_teleport_invalidation():
    tele_ok = audit_tripinfo_row({"id": "v1", "teleported": "0"}, is_probe=True)
    tele_miss = audit_tripinfo_row({"id": "v2"}, is_probe=True)
    tele_bad = audit_tripinfo_row({"id": "v3", "teleported": "1"}, is_probe=True)
    assert tele_ok.valid and tele_ok.teleport_count == 0
    assert tele_miss.teleport_count is None and not tele_miss.valid
    assert not tele_bad.valid and tele_bad.invalid_reason == "probe_teleport_invalid"
    comp = classify_probe_completion(
        completed=False,
        duration_s=float("nan"),
        arrival_s=None,
        teleport=tele_bad,
    )
    assert not comp["valid"]
    assert "incomplete_trip" in comp["reasons"]
    assert "probe_teleport_invalid" in comp["reasons"]


def test_missing_tripinfo_not_zero_teleports(tmp_path):
    xml = tmp_path / "s.xml"
    xml.write_text(
        '<?xml version="1.0"?><summary><step time="10"/></summary>',
        encoding="utf-8",
    )
    aud = parse_summary_teleport_max(xml)
    assert aud.teleport_count is None


def test_delayed_insertion_identity_arrival_requested_equals_duration_plus_delay():
    ok, parts = verify_arrival_timing_identity(
        requested_departure_s=1500.0,
        depart_actual_s=1590.0,
        arrival_actual_s=1670.0,
        duration_s=80.0,
    )
    assert ok
    assert abs(parts["arrival_minus_requested_s"] - (parts["duration_plus_delay_s"])) < 1e-6
    assert parts["insertion_delay_s"] == 90.0


def test_paired_case_common_path_exact_tie():
    rows = [
        _base_assign(policy="B1", duration_s=200.0, assignment_id="b1"),
        _base_assign(policy="B3", duration_s=200.0, assignment_id="b3"),
    ]
    assign = build_assignment_table(rows)
    joined = assign.copy()
    cdf = worst_pair_contrast(joined, "duration_s", "B1", "B3")
    assert len(cdf) == 1
    assert cdf.iloc[0]["delta_a_minus_b"] == 0.0


def test_join_outcomes_restores_all_roles():
    rows = [
        _base_assign(policy="B1", assignment_id="a1"),
        _base_assign(policy="B3", assignment_id="a2"),
    ]
    assign = build_assignment_table(rows)
    _, full = dedupe_executions(assign)
    outcomes = pd.DataFrame(
        [{"execution_key": full.iloc[0]["execution_key"], "duration_s": 123.0, "completed": True}]
    )
    joined = join_outcomes_to_roles(full, outcomes)
    assert len(joined) == 2
    assert joined["duration_s"].notna().all()


def test_endpoints_shared_origin_in_route_and_initial_edge_cost():
    g = _tiny_graph()
    rec = endpoint_record(origin_edge="a", site_edge="c", continuation_edges=["b", "c"])
    assert rec["sumo_route_edges"] == ["a", "b", "c"]
    assert sumo_route_edges("a", "b c") == ["a", "b", "c"]
    adj = adjust_model_estimate_s(20.0, g, "a", lambda e: g.edges[e].free_flow_time_s)
    assert adj == 30.0  # 20 + 10s origin edge


def test_holdout_unseal_blocked_when_gate_c_failed():
    allowed, detail = holdout_release_allowed()
    assert not allowed
    assert detail["legacy_holdout_status"] == "LOCKED_after_gate_C_fail"
    with pytest.raises(HoldoutReleaseBlockedError):
        from dart_ev.stage5.holdout_guard import assert_holdout_release_allowed

        assert_holdout_release_allowed()
    result = unseal_holdouts()
    assert result.get("blocked") is True
    assert result.get("unsealed") is False
    from dart_ev.paths import project_root

    freeze = json.loads((project_root() / "results" / "stage4" / "freeze.json").read_text(encoding="utf-8"))
    assert freeze.get("holdout_unsealed") is False


def test_rejoin_assignments_cardinality_144_from_shared_routes_pattern():
    """Regression shape: 2 assignments / 1 execution when only policy differs."""
    shared = "exec_hash"
    rows = []
    for pol in ("B1", "B3"):
        for role in ("primary", "secondary"):
            rows.append(
                _base_assign(
                    policy=pol,
                    role=role,
                    site_id=f"s_{role}",
                    assignment_id=f"{pol}_{role}",
                    path_hash=shared if role == "primary" else f"{shared}_{role}",
                    arrival_edge="c" if role == "primary" else "b",
                )
            )
    assign = build_assignment_table(rows)
    audit = audit_cardinality(assign)
    assert audit["n_role_assignments"] == 4
    assert audit["n_unique_executions"] >= 2