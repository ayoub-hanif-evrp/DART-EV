# STEP 14R-H1 audit findings (H1.3)

**Audited tip:** `fd0a75d` / freeze `9864604`  
**Scope:** `revised_pilot.py`, `dynamic_repair.py` (+ `refine` seed path)

| # | Finding | Verdict | Repair |
|---|---|---|---|
| 1 | Oracle validation re-invokes the measured method rather than validating recorded output | **CONFIRMED** | Record thresholds during timed query; oracle validates recorded rows only |
| 2 | Extra oracle invocations may warm/mutate caches | **CONFIRMED** | Same as (1); targeted test asserts no method call during oracle |
| 3 | Dynamic lifecycle timing omits certificate construction and evidence verification | **CONFIRMED** | Split `query_ms` / `cert_serialize_ms` / `checker_ms`; report solver-only vs total certified-service lifecycle |
| 4 | Dynamic reuse seeds a fresh `MaterializedSubgraph` + bound engine; does not retain complete bound tables | **CONFIRMED** | Explicit disclosure + diagnostics `bound_tables_retained=false`; no claim of fully persistent dynamic certificates |
| 5 | Early-decision counters do not prove early termination vs a complete matched query | **CONFIRMED** | Counters split into status counts vs `early_vs_matched_exact` (requires paired uncapped exact expansion) |

Negative results and mismatched-service comparisons remain forbidden.
