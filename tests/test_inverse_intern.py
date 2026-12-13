"""STEP 12: Inverse interning preserves semantics."""

from dart_ev.incremental.energy import (
    Inverse,
    clear_inverse_cache,
    inverse_cache_info,
    reverse_steps,
)
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.reference import full_direct


def test_intern_shares_identity_for_identical_samples():
    clear_inverse_cache()
    a = Inverse.compile((3, -1, 2), 20, 3)
    b = Inverse.compile((3, -1, 2), 20, 3)
    assert a is b
    info = inverse_cache_info()
    assert info.hits >= 1


def test_intern_matches_uncached_math():
    clear_inverse_cache()
    samples = (4, -2, 7, -3)
    capacity, reserve = 30, 2
    inv = Inverse.compile(samples, capacity, reserve)
    for q in range(reserve, capacity + 1):
        assert inv.requirement(q) == reverse_steps(samples, q, capacity, reserve)


def test_demo_graph_unaffected_by_intern():
    clear_inverse_cache()
    g = demo_graph()
    a = full_direct(g)[0]
    clear_inverse_cache()
    b = full_direct(demo_graph())[0]
    assert a == b
