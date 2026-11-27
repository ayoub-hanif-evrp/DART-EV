"""Reload saved route witness tables and independently verify hashes and costs."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from dart_ev.accessibility.verify import independent_traverse
from dart_ev.network.graph import NetworkGraph
from dart_ev.paths import project_root
from dart_ev.util.hashing import hash_edge_sequence


def load_witness_table(path: Path | None = None) -> pd.DataFrame:
    path = path or (project_root() / "results" / "stage4" / "development_paths.csv")
    if not path.is_file():
        return pd.DataFrame()
    return pd.read_csv(path)


def _site_edge_from_row(row: pd.Series, sites: dict[str, str] | None) -> str:
    sid = str(row.get("site_id", ""))
    if sites and sid in sites:
        return sites[sid]
    edges = str(row.get("edges", "")).split()
    return edges[-1] if edges else sid


def validate_witness_row(
    graph: NetworkGraph,
    row: pd.Series,
    *,
    origin_edge: str | None = None,
    site_edge: str | None = None,
    time_of: Callable[[str], float] | None = None,
    energy_of: Callable[[str], float] | None = None,
    budget_kwh: float = 1e9,
) -> dict[str, Any]:
    edges = [e for e in str(row.get("edges", "")).split() if e]
    dest = origin_edge or str(row.get("dest_edge", ""))
    site = site_edge or str(row.get("site_id", ""))
    stored_hash = str(row.get("path_hash", ""))
    recomputed_hash = hash_edge_sequence(edges)
    t_of = time_of or (lambda e: graph.edges[e].free_flow_time_s if e in graph.edges else float("inf"))
    e_of = energy_of or (lambda e: 0.0)

    vr = independent_traverse(
        graph,
        edges,
        origin_edge=dest,
        dest_site_edge=site if site in graph.edges else (edges[-1] if edges else site),
        time_of=t_of,
        energy_of=e_of,
        budget_kwh=budget_kwh,
        expected_path_id=stored_hash if stored_hash else None,
    )
    hash_ok = stored_hash == recomputed_hash if stored_hash else True
    time_ok = (
        abs(vr.recomputed_time_s - float(row.get("pred_time_s", float("nan")))) < 1e-4
        if math.isfinite(float(row.get("pred_time_s", float("nan"))))
        else False
    )
    return {
        "dest_edge": dest,
        "scenario": row.get("scenario"),
        "policy": row.get("policy"),
        "role": row.get("role"),
        "site_id": row.get("site_id"),
        "path_hash_stored": stored_hash,
        "path_hash_recomputed": recomputed_hash,
        "hash_match": hash_ok and vr.ok,
        "verify_ok": vr.ok,
        "reasons": vr.reasons,
        "recomputed_time_s": vr.recomputed_time_s,
        "stored_pred_time_s": row.get("pred_time_s"),
        "time_match": time_ok and vr.ok,
    }


def check_site_distinctness(df: pd.DataFrame) -> dict[str, Any]:
    """k=2 rows must use two distinct physical sites per case×policy."""
    if df.empty or "k" not in df.columns:
        return {"ok": True, "violations": []}
    violations: list[dict[str, Any]] = []
    sub = df[df["k"] == 2]
    for (dest, scenario, dep, policy), g in sub.groupby(["dest_edge", "scenario", "departure_s", "policy"]):
        sites = g["site_id"].astype(str).tolist()
        if len(set(sites)) < len(sites):
            violations.append(
                {
                    "dest_edge": dest,
                    "scenario": scenario,
                    "departure_s": dep,
                    "policy": policy,
                    "sites": sites,
                }
            )
    return {"ok": len(violations) == 0, "n_violations": len(violations), "violations": violations[:50]}


def validate_witness_table(
    df: pd.DataFrame,
    graph: NetworkGraph,
    *,
    policies: set[str] | None = None,
    time_of: Callable[[str], float] | None = None,
    energy_of: Callable[[str], float] | None = None,
    max_rows: int | None = None,
) -> dict[str, Any]:
    if df.empty:
        return {"status": "empty", "n_checked": 0}
    policies = policies or {"B1", "B3"}
    sub = df[df["policy"].isin(policies)].copy()
    if max_rows is not None:
        sub = sub.head(max_rows)
    rows = [
        validate_witness_row(graph, sub.iloc[i], time_of=time_of, energy_of=energy_of)
        for i in range(len(sub))
    ]
    vdf = pd.DataFrame(rows)
    distinct = check_site_distinctness(df)
    return {
        "status": "ok",
        "n_checked": int(len(vdf)),
        "n_ok": int(vdf["verify_ok"].sum()) if not vdf.empty else 0,
        "hash_match_fraction": float(vdf["hash_match"].mean()) if not vdf.empty else 0.0,
        "time_match_fraction": float(vdf["time_match"].mean()) if not vdf.empty else 0.0,
        "site_distinctness": distinct,
        "failures_sample": vdf.loc[~vdf["verify_ok"]].head(20).to_dict(orient="records") if not vdf.empty else [],
    }