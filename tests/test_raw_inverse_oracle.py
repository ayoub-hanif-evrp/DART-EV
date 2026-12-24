"""Independent raw-sample inverse checks. Does not import Index or repair."""

from __future__ import annotations

import random

from dart_ev.incremental.energy import INF, Inverse, reverse_steps


def apply_samples_forward(samples, start, capacity, reserve):
    """Apply ordered signed samples. Return arrival charge or None."""
    charge = start
    if charge < reserve or charge > capacity:
        return None
    for demand in samples:
        charge -= demand
        if charge < reserve:
            return None
        if charge > capacity:
            charge = capacity
    return charge


def enumerate_min_start(samples, downstream, capacity, reserve):
    """Smallest start in [reserve, capacity] that can finish at ``downstream``."""
    if downstream is INF:
        return INF
    for start in range(reserve, capacity + 1):
        arrival = apply_samples_forward(samples, start, capacity, reserve)
        if arrival is not None and arrival >= downstream:
            return start
    return INF


def test_manuscript_order_example_plus5_minus5():
    capacity, reserve = 10, 2
    consume_then_recover = (5, -5)
    recover_then_consume = (-5, 5)
    # Downstream requirement equals the reserve: only the ordered samples matter.
    a = enumerate_min_start(consume_then_recover, reserve, capacity, reserve)
    b = enumerate_min_start(recover_then_consume, reserve, capacity, reserve)
    assert a == 7
    assert b == 2
    assert Inverse.compile(consume_then_recover, capacity, reserve).requirement(reserve) == a
    assert Inverse.compile(recover_then_consume, capacity, reserve).requirement(reserve) == b
    assert reverse_steps(consume_then_recover, reserve, capacity, reserve) == a
    assert reverse_steps(recover_then_consume, reserve, capacity, reserve) == b


def test_empty_sequence_and_zero_demand():
    capacity, reserve = 10, 2
    for samples in ((), (0,), (0, 0)):
        inv = Inverse.compile(samples, capacity, reserve)
        for downstream in list(range(reserve, capacity + 1)) + [INF]:
            expected = enumerate_min_start(samples, downstream, capacity, reserve)
            assert inv.requirement(downstream) == expected
            assert reverse_steps(samples, downstream, capacity, reserve) == expected


def test_reserve_equals_capacity_and_impossible_moves():
    inv = Inverse.compile((0,), 10, 10)
    assert inv.requirement(10) == 10
    assert enumerate_min_start((0,), 10, 10, 10) == 10
    inv = Inverse.compile((11,), 10, 2)
    for downstream in range(2, 11):
        assert inv.requirement(downstream) is INF
        assert enumerate_min_start((11,), downstream, 10, 2) is INF


def test_clipping_after_recuperation_and_intermediate_reserve():
    capacity, reserve = 10, 2
    samples = (8, -50)
    inv = Inverse.compile(samples, capacity, reserve)
    # Start 10: 10-8=2, then clip 2-(-50) to 10.
    assert apply_samples_forward(samples, 10, capacity, reserve) == 10
    assert apply_samples_forward(samples, 9, capacity, reserve) is None
    for downstream in range(reserve, capacity + 1):
        assert inv.requirement(downstream) == enumerate_min_start(
            samples, downstream, capacity, reserve)

    mid = (9, -9)
    inv = Inverse.compile(mid, 20, 5)
    assert apply_samples_forward(mid, 13, 20, 5) is None
    assert apply_samples_forward(mid, 14, 20, 5) == 14
    assert inv.requirement(5) == 14


def test_compiled_inverse_agrees_on_exhaustive_small_domain():
    capacity, reserve = 8, 1
    sequences = [
        (),
        (0,),
        (3,),
        (-3,),
        (5, -5),
        (-5, 5),
        (2, 2, -1),
        (-2, 4, -2),
        (8,),
        (9,),
        (1, -8, 1),
    ]
    for samples in sequences:
        inv = Inverse.compile(samples, capacity, reserve)
        previous = None
        for downstream in range(reserve, capacity + 1):
            got = inv.requirement(downstream)
            expected = enumerate_min_start(samples, downstream, capacity, reserve)
            assert got == expected, (samples, downstream, got, expected)
            if previous is not None and got is not INF and previous is not INF:
                assert got >= previous
            previous = got
        assert inv.requirement(INF) is INF
        if previous is INF:
            # Once a finite map becomes infeasible it stays infeasible? Not
            # required in general; only check compiled vs enumerated.
            pass
        else:
            # Values above capacity are outside the admissible domain.
            assert inv.requirement(capacity) == enumerate_min_start(
                samples, capacity, capacity, reserve)


def test_randomized_inverse_against_raw_enumeration():
    rng = random.Random(20261224)
    mismatches = 0
    cases = 0
    for _ in range(80):
        capacity = rng.randint(4, 16)
        reserve = rng.randint(0, capacity)
        length = rng.randint(0, 5)
        samples = tuple(rng.randint(-6, 8) for _ in range(length))
        inv = Inverse.compile(samples, capacity, reserve)
        for downstream in range(reserve, capacity + 1):
            cases += 1
            got = inv.requirement(downstream)
            expected = enumerate_min_start(samples, downstream, capacity, reserve)
            if got != expected or reverse_steps(samples, downstream, capacity, reserve) != expected:
                mismatches += 1
    assert mismatches == 0
    assert cases >= 80
