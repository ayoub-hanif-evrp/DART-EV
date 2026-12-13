"""Equal-service timing and statistics contract (STEP 14R-A).

Oracle / reference validation must run outside method timers.
"""

from __future__ import annotations

from time import perf_counter_ns


def conventional_median(xs):
    """Median of finite numeric samples (average of two middles when n even)."""
    vals = sorted(x for x in xs if x is not None)
    n = len(vals)
    if not n:
        return None
    if n % 2 == 1:
        return vals[n // 2]
    return (vals[n // 2 - 1] + vals[n // 2]) / 2.0


def ms_since(started_ns):
    return (perf_counter_ns() - started_ns) / 1e6


def empty_timing_row():
    return {
        "graph_build_ms": 0.0,
        "method_prep_ms": 0.0,
        "query_ms": 0.0,
        "cert_serialize_ms": 0.0,
        "checker_ms": 0.0,
        "oracle_validation_ms": 0.0,
        "update_ms": 0.0,
        "total_service_ms": 0.0,
        "total_solver_ms": 0.0,
        # Explicit certified-service lifecycle buckets (14R-H1).
        "lifecycle_solver_only_ms": 0.0,
        "lifecycle_cert_serialize_ms": 0.0,
        "lifecycle_checker_ms": 0.0,
        "lifecycle_certified_service_ms": 0.0,
    }


TIMING_CONTRACT_ID = "dart-ev-timing-v2-h1"
# v2-h1 clarifies: oracle must validate recorded outputs; never re-enter measured methods.
ORACLE_MUST_USE_RECORDED_OUTPUT = True