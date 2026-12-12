"""STEP 04C: fair harness smoke lifecycle and accounting."""

from dart_ev.comparators.harness import METHOD_IDS, HARNESS_COMPONENTS, smoke_lifecycle, validate_thresholds
from dart_ev.incremental import Arc, Batch
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.realism.benchmark_boundaries import COMPONENTS


def test_smoke_lifecycle_demo_graph():
    graph = demo_graph()
    batches = [
        Batch(),  # no-op
        Batch(upsert=(Arc(10, 0, 1, (2, -1)),)),
        Batch(terminals=((2, 101, False),)),
        Batch(delete=(10,)),
        Batch(terminals=((2, 101, True),)),
    ]
    result = smoke_lifecycle(graph, batches, k=2, source=0, seed=42)
    assert result.ok, (result.mismatches, result.failures)
    assert set(result.method_order) == set(METHOD_IDS)
    assert result.environment["validation"] == "full_direct outside timer"
    assert any(r["phase"] == "cold" for r in result.records)
    assert any(r["phase"].startswith("revision-") for r in result.records)


def test_timer_components_cover_contract():
    for name in COMPONENTS:
        assert name in HARNESS_COMPONENTS
    for extra in (
        "dependency_invalidation_ms",
        "digest_generation_ms",
        "cache_lookup_ms",
        "certificate_validation_ms",
    ):
        assert extra in HARNESS_COMPONENTS


def test_validate_rejects_wrong_values():
    graph = demo_graph()
    ok, _ = validate_thresholds(graph, 0, 2, [{"site": 101, "threshold_wh": 999}])
    assert not ok


def test_method_order_is_seeded():
    g1, g2 = demo_graph(), demo_graph()
    r1 = smoke_lifecycle(g1, [Batch()], seed=7)
    r2 = smoke_lifecycle(g2, [Batch()], seed=7)
    assert r1.method_order == r2.method_order
    g3 = demo_graph()
    r3 = smoke_lifecycle(g3, [Batch()], seed=8)
    # Extremely likely different; if equal, still a valid shuffle outcome — only check type.
    assert len(r3.method_order) == len(METHOD_IDS)
