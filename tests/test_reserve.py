import math

from dart_ev.routing.reserve import compute_Ak, compute_Qk, compute_Rk, kth_site_energy


def test_k_order_distinct_sites_not_plugs():
    reqs = [3.0, 3.0, 5.0, 8.0]
    assert kth_site_energy(reqs, 2) == 3.0


def test_k_insufficient_sites():
    assert math.isinf(kth_site_energy([1.0], 2))


def test_Rk_Qk():
    Rk = compute_Rk(4.0, 0.05, 20.0)
    assert Rk == 5.0
    Qk = compute_Qk(3.0, Rk, 20.0)
    assert Qk == 0.4


def test_Ak_k2():
    assert compute_Ak([1.0, 2.0, 3.0], 2) == 2.0