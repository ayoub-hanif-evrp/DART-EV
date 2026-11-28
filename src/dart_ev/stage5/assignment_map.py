"""Many-to-one route execution vs policy-role assignment map (Stage 5)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import pandas as pd

EXECUTION_KEY_FIELDS = (
    "scenario",
    "seed",
    "requested_dep_s",
    "origin_edge",
    "origin_pos_m",
    "arrival_edge",
    "arrival_pos_m",
    "profile",
    "path_hash",
    "experiment_version",
)

ASSIGNMENT_KEY_FIELDS = (
    "case_id",
    "policy",
    "k",
    "site_id",
    "role",
)


def _safe_str(v: Any) -> str:
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) else str(v)


def execution_key_from_row(row: pd.Series | dict[str, Any]) -> tuple[Any, ...]:
    if isinstance(row, pd.Series):
        row = row.to_dict()
    return tuple(_safe_str(row.get(f)) for f in EXECUTION_KEY_FIELDS)


def assignment_key_from_row(row: pd.Series | dict[str, Any]) -> tuple[Any, ...]:
    if isinstance(row, pd.Series):
        row = row.to_dict()
    case_id = row.get("case_id")
    if case_id is None:
        case_id = "|".join(
            [
                _safe_str(row.get("dest_edge", row.get("case_dest"))),
                _safe_str(row.get("scenario")),
                str(int(row.get("departure_s", row.get("requested_dep_s", 0)) or 0)),
            ]
        )
    return (
        _safe_str(case_id),
        _safe_str(row.get("policy")),
        int(row.get("k", 1) or 1),
        _safe_str(row.get("site_id")),
        _safe_str(row.get("role", "primary")),
    )


def build_assignment_table(
    rows: list[dict[str, Any]] | pd.DataFrame,
    *,
    experiment_version: str = "stage5-v1",
    default_seed: int = 0,
    default_profile: str = "dacia_spring",
    origin_pos_m: float = 0.0,
    arrival_pos_m: str = "end",
) -> pd.DataFrame:
    """Normalize planned policy-role rows with execution and assignment keys."""
    df = pd.DataFrame(rows) if not isinstance(rows, pd.DataFrame) else rows.copy()
    if df.empty:
        return df

    out_rows: list[dict[str, Any]] = []
    for i, r in df.iterrows():
        row = r.to_dict() if hasattr(r, "to_dict") else dict(r)
        dest = row.get("dest_edge", row.get("case_dest", row.get("case_id")))
        dep = int(row.get("departure_s", row.get("requested_dep_s", 0)) or 0)
        case_id = row.get("case_id") or f"{dest}|{row.get('scenario')}|{dep}"
        origin = row.get("origin_edge", dest)
        site = row.get("site_id", "")
        arrival = row.get("arrival_edge", row.get("site_edge", site))
        enriched = {
            **row,
            "assignment_id": row.get("assignment_id", f"a{i}"),
            "case_id": case_id,
            "requested_dep_s": dep,
            "origin_edge": _safe_str(origin),
            "origin_pos_m": float(row.get("origin_pos_m", origin_pos_m)),
            "arrival_edge": _safe_str(arrival),
            "arrival_pos_m": row.get("arrival_pos_m", arrival_pos_m),
            "seed": int(row.get("seed", default_seed)),
            "profile": _safe_str(row.get("profile", default_profile)),
            "experiment_version": _safe_str(row.get("experiment_version", experiment_version)),
            "path_hash": _safe_str(row.get("path_hash", "")),
        }
        enriched["execution_key"] = "|".join(str(x) for x in execution_key_from_row(enriched))
        enriched["assignment_key"] = "|".join(str(x) for x in assignment_key_from_row(enriched))
        out_rows.append(enriched)
    return pd.DataFrame(out_rows)


def dedupe_executions(assignments: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per unique execution key; retain all assignment keys via join."""
    if assignments.empty:
        return assignments.copy(), assignments.copy()
    if "execution_key" not in assignments.columns:
        assignments = build_assignment_table(assignments)
    exec_df = (
        assignments.sort_values("assignment_id")
        .drop_duplicates(subset=["execution_key"], keep="first")
        .reset_index(drop=True)
    )
    exec_df = exec_df.copy()
    exec_df["execution_id"] = [f"exec_{i}" for i in range(len(exec_df))]
    key_to_exec = dict(zip(exec_df["execution_key"], exec_df["execution_id"]))
    assign = assignments.copy()
    assign["execution_id"] = assign["execution_key"].map(key_to_exec)
    return exec_df, assign


def join_outcomes_to_roles(
    assignments: pd.DataFrame,
    outcomes: pd.DataFrame,
    *,
    outcome_on: str = "execution_key",
) -> pd.DataFrame:
    """Join simulated trip outcomes back onto every policy-role assignment."""
    if assignments.empty:
        return assignments.copy()
    assign = build_assignment_table(assignments) if "execution_key" not in assignments.columns else assignments.copy()
    out = outcomes.copy()
    if outcome_on not in out.columns:
        if "execution_id" in out.columns:
            outcome_on = "execution_id"
        else:
            out["execution_key"] = out.apply(
                lambda r: "|".join(str(x) for x in execution_key_from_row(r)), axis=1
            )
            outcome_on = "execution_key"
    merged = assign.merge(out, on=outcome_on, how="left", suffixes=("", "_out"))
    return merged


def audit_cardinality(
    assignments: pd.DataFrame,
    joined: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Cardinality audit: assignments, unique executions, join coverage, duplicate IDs."""
    assign = build_assignment_table(assignments) if "execution_key" not in assignments.columns else assignments
    n_assign = len(assign)
    n_exec = int(assign["execution_key"].nunique()) if n_assign else 0
    dup_assign_ids = (
        int(assign["assignment_id"].duplicated().sum()) if "assignment_id" in assign.columns else 0
    )
    exec_counts = assign.groupby("execution_key").size()
    many_to_one = int((exec_counts > 1).sum())
    max_fanout = int(exec_counts.max()) if n_exec else 0

    k2 = assign[assign["k"] == 2] if "k" in assign.columns else assign
    missing_secondary: list[str] = []
    if not k2.empty and "role" in k2.columns:
        for case_key, g in k2.groupby(["case_id", "policy"]):
            roles = set(g["role"].astype(str))
            if "secondary" not in roles:
                missing_secondary.append("|".join(str(x) for x in (case_key if isinstance(case_key, tuple) else (case_key,))))

    # Prefer explicit joined table; otherwise treat assignments that already
    # carry outcome columns (e.g. role_outcomes) as the join result.
    join_src = joined if joined is not None and not joined.empty else None
    if join_src is None and "duration_s" in assign.columns:
        join_src = assign
    outcome_joined = 0
    outcome_missing = n_assign
    if join_src is not None and not join_src.empty:
        ok_col = join_src.get("outcome_joined")
        if ok_col is None and "duration_s" in join_src.columns:
            outcome_joined = int(join_src["duration_s"].notna().sum())
        elif ok_col is not None:
            outcome_joined = int(ok_col.sum())
        outcome_missing = n_assign - outcome_joined

    distinct_sites_ok = True
    site_violations: list[str] = []
    if "k" in assign.columns and assign["k"].eq(2).any():
        for case_key, g in assign[assign["k"] == 2].groupby(["case_id", "policy"]):
            sites = g["site_id"].astype(str).tolist()
            if len(set(sites)) < len(sites):
                distinct_sites_ok = False
                site_violations.append("|".join(str(x) for x in (case_key if isinstance(case_key, tuple) else (case_key,))))

    return {
        "n_role_assignments": n_assign,
        "n_unique_executions": n_exec,
        "dedupe_ratio": float(n_assign / n_exec) if n_exec else float("nan"),
        "many_to_one_execution_groups": many_to_one,
        "max_assignments_per_execution": max_fanout,
        "duplicate_assignment_ids": dup_assign_ids,
        "k2_groups_missing_secondary": missing_secondary,
        "k2_distinct_sites_ok": distinct_sites_ok,
        "k2_duplicate_site_groups": site_violations,
        "outcome_rows_joined": outcome_joined,
        "outcome_rows_missing": outcome_missing,
        "accounting_complete": outcome_missing == 0 and dup_assign_ids == 0,
    }


def worst_pair_contrast(
    joined: pd.DataFrame,
    metric: str,
    pol_a: str,
    pol_b: str,
) -> pd.DataFrame:
    """Per-case worst-of-roles contrast; drops nonfinite pairs."""
    rows: list[dict[str, Any]] = []
    for (case_id, scenario), g in joined.groupby(["case_id", "scenario"]):
        a = g[g["policy"] == pol_a]
        b = g[g["policy"] == pol_b]
        if a.empty or b.empty:
            continue

        def worst_val(gg: pd.DataFrame) -> float:
            if gg.empty or metric not in gg.columns:
                return float("nan")
            vals = [float(x) for x in gg[metric] if x is not None and math.isfinite(float(x))]
            return float(max(vals)) if vals else float("nan")

        va = worst_val(a)
        vb = worst_val(b)
        if not (math.isfinite(va) and math.isfinite(vb)):
            continue
        rows.append(
            {
                "case_id": case_id,
                "scenario": scenario,
                "delta_a_minus_b": va - vb,
                "a": va,
                "b": vb,
            }
        )
    return pd.DataFrame(rows)


def verify_arrival_timing_identity(
    requested_departure_s: float,
    depart_actual_s: float,
    arrival_actual_s: float,
    duration_s: float,
    *,
    tol: float = 1.0,
) -> tuple[bool, dict[str, float]]:
    """Check arrival−requested ≈ duration + insertion delay within tolerance."""
    delay = depart_actual_s - requested_departure_s
    lhs = arrival_actual_s - requested_departure_s
    rhs = duration_s + delay
    ok = math.isfinite(lhs) and math.isfinite(rhs) and abs(lhs - rhs) <= tol
    return ok, {"arrival_minus_requested_s": lhs, "duration_plus_delay_s": rhs, "insertion_delay_s": delay}