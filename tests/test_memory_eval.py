"""STEP 12: memory eval artifacts / methodology smoke."""

from pathlib import Path

from dart_ev.incremental.memory_eval import METHODS, run_method


ROOT = Path(__file__).resolve().parents[1]


def test_run_method_graph_only():
    row = run_method("graph-only", seed=12001, revisions=1)
    assert row["method"] == "graph-only"
    assert row["n_states"] >= 1
    assert "tracemalloc_peak_bytes" in row


def test_methods_list_covers_prompt():
    assert "graph-only" in METHODS
    assert "index-topk" in METHODS
    assert "cert-baseline" in METHODS


def test_memory_eval_artifacts_if_present():
    out = ROOT / "results" / "v2" / "memory_eval"
    if not (out / "summary.json").exists():
        return
    text = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "Isolated memory" in text
    assert "Inverse" in text
