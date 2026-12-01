from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.energy import Inverse, LIMIT, reverse_steps
from dart_ev.incremental.fixtures import demo_graph, demo_metadata
from dart_ev.incremental.schema import digest, load_index, pack_graph, pack_index, write
from dart_ev.incremental.verification import exhaustive, label_rows, randomized


def test_exhaustive():
    assert exhaustive()["graphs"] == 13_824


def test_randomized():
    assert randomized()["batches"] == 2200


def test_domains_and_clipping():
    assert reverse_steps((7, -7), 3, 9, 3) is None
    assert reverse_steps((-7, 7), 3, 9, 3) is None
    assert reverse_steps((6, -8, 3), 3, 9, 3) == 9
    assert Inverse.compile((-LIMIT, -LIMIT, LIMIT), LIMIT, 0).requirement(0) == 0
    assert Inverse.compile((LIMIT, LIMIT, -LIMIT), LIMIT, 0).requirement(0) is None
    assert Inverse.compile((0,), LIMIT, 0).requirement(None) is None
    with pytest.raises(ValueError):
        Grid(0, 4, 1, 0, 0)
    with pytest.raises(ValueError):
        Grid(0, 4, 3, 9, 0)
    with pytest.raises(ValueError):
        Graph(Grid(0, 1, 1, 1, 0), [("x", 0), ("x", 1)], [Arc(0, 0, 1, (LIMIT + 1,))])
    empty = Index(Graph(Grid(0, 0, 1, 1, 1), []), 1)
    assert empty.apply(Batch()).recomputed == 0
    assert Index(demo_graph(), 9).query(0, 20)["kth_wh"] is None
    assert Index(demo_graph(), 1).query(3, 3)["witnesses"][0]["arc_ids"] == []
    assert Index(demo_graph(), 1).query(0, 2)["status"] == "unreachable"


def test_reserve_floor_ties_membership_and_witness_replacement():
    # At layer 1 site 9 is strictly cheaper, but a regenerative predecessor ties it with 1.
    grid = Grid(0, 3, 1, 12, 2)
    states = [("x", i) for i in range(4)] + [("y", 2)]
    initial = [Arc(0, 0, 1, (-7,)), Arc(1, 1, 2, (0,)), Arc(2, 1, 4, (3,)),
               Arc(3, 1, 2, (0,)), Arc(4, 1, 3, (8,))]
    terminals = [(2, 9), (3, 4), (4, 1)]
    index = Index(Graph(grid, states, initial, terminals), 1)
    oracle = Index(Graph(grid, states, initial, terminals), 1)
    assert index.query(0, 2)["witnesses"][0]["site"] == 9
    for batch, expected in (
        (Batch(delete=(1,)), [0, 3]),
        (Batch(delete=(3,)), [0, 2]),
        (Batch(upsert=(initial[1],)), [0, 1]),
        (Batch(upsert=(Arc(2, 1, 4, (-1,)),), terminals=((3, 4, False),)), [0, 2]),
    ):
        stats = index.apply(batch)
        oracle.apply(batch, rebuild=True)
        assert label_rows(index) == label_rows(oracle)
        assert index.query(0, 2)["witnesses"][0]["arc_ids"] == expected
        assert stats.recomputed >= 1
    assert index.apply(Batch(upsert=(Arc(2, 1, 4, (-1,)),))).recomputed == 0


def test_atomicity_and_serialization(tmp_path):
    index = Index(demo_graph(), 2)
    meta = demo_metadata()
    before = pack_index(index, meta)
    malformed = (
        Batch(upsert=(Arc(0, 0, 1, (-4,)), Arc(4, 2, 1, (0,)))),
        Batch(delete=(0, 0)),
        Batch(delete=(437,)),
        Batch(upsert=(Arc(0, 0, 1, (True,)),)),
        Batch(upsert=(Arc(0, 0, 1, (1,)),), terminals=((2, 0, 1),)),
    )
    for batch in malformed:
        with pytest.raises(ValueError):
            index.apply(batch)
        assert pack_index(index, meta) == before
    restored, restored_meta = load_index(before, pack_graph(index.graph, meta))
    assert restored_meta == meta
    assert pack_index(restored, meta) == before
    wrong = pack_graph(index.graph, meta | {"forecast_issue_utc": "2026-01-01T01:00:00+00:00"})
    with pytest.raises(ValueError, match="different graph"):
        load_index(before, wrong)
    corrupt = deepcopy(before)
    corrupt["index"]["labels"][0][0][-1] = 99
    corrupt["sha256"] = digest(corrupt["index"])
    with pytest.raises(ValueError, match="rebuild"):
        load_index(corrupt)
    label = next(iter(index.rows[0].values()))
    index.rows[0][label.site] = replace(label, arc_id=99)
    with pytest.raises(ValueError, match="stale witness"):
        index.witness(0, label.site)


def test_cli_and_hash_seed(tmp_path):
    workspace = Path(__file__).resolve().parents[1]
    env = os.environ | {"PYTHONPATH": str(workspace / "src")}
    exe = [sys.executable, "-m", "dart_ev.incremental.cli"]
    baseline = []
    for hashseed in ("81", "222"):
        result = subprocess.check_output(exe + ["demo"], cwd=tmp_path, env=env | {"PYTHONHASHSEED": hashseed})
        baseline.append(result)
    assert baseline[0] == baseline[1]
    graph, index, updated, batch = [tmp_path / (name + ".json") for name in ("graph", "index", "updated", "batch")]
    subprocess.check_call(exe + ["demo", "--graph-out", str(graph)], env=env)
    subprocess.check_call(exe + ["validate", str(graph)], env=env)
    subprocess.check_call(exe + ["build-index", str(graph), str(index)], env=env)
    write(batch, {"schema": 1, "upsert": [[1, 1, 2, [8]]]})
    subprocess.check_call(exe + ["apply-updates", str(index), str(batch), str(updated)], env=env)
    query = subprocess.check_output(exe + ["query", str(updated), "0", "12"], env=env)
    assert json.loads(query) == json.loads(baseline[0])["after"]
    bad = subprocess.run(exe + ["query", str(updated), "99", "12"], capture_output=True, env=env)
    assert bad.returncode == 2 and json.loads(bad.stderr)["status"] == "invalid_input"
