# Fair benchmark contract (frozen, review step 6)

Machine-readable freeze: `configs/review_benchmark_protocol.yaml` (schema 1) and immutable lock `configs/review_benchmark.lock.json`. Menu comparator freeze: `configs/menu_protocol.yaml`. Smoke/preflight receipt: `results/verification/benchmark_smoke.json`. **Step 7 executed** under this freeze; confirmatory receipt: `results/verification/fair_campaign_receipt.json`.

## Equal services

Every exact method exposes the same four services through `dart_ev.realism.service_adapters`:

| Service | Output |
|---|---|
| Rank thresholds only | Sorted finite minimum starting-charge thresholds for up to k distinct sites; `insufficient_sites` when fewer than k |
| Thresholds + witnesses | Same thresholds, retained site identities (valid alternatives at ties), legal witness at each threshold |
| Known battery | Capped count/decision for at least k distinct reachable sites at one specified starting energy; matching witnesses if enabled |
| Battery sweep | The same prescribed battery levels and outputs for every method; all calls counted |

Methods: maintained top-k index (repair), full compressed rebuild, sparse all-site (service truncated to k; storage retains all sites), demand-driven backward (shared memoization, witness reconstruction when requested), exact forward search (early stop for known-charge). Approximate: physical menus from Step 5 — completeness and latency only, never exact. At equal thresholds, alternative valid site IDs/witnesses are accepted; threshold values must agree with the all-site direct inverse frontier.

## Cost boundaries

Defined in `dart_ev.realism.benchmark_boundaries` before any confirmatory timing:

1. **Shared preconstructed graph** — cold solver setup and query, warm query, graph-update plus solver service; identical graph/patch; component costs separate.
2. **End-to-end request lifecycle** — cold build and all subsequent revisions/queries, including each method's actual graph construction (or explicitly shared infrastructure). A one-origin baseline is not charged for an eight-origin graph unless the workload makes that graph available.

Lifecycle total: `T_initial_setup + T_initial_queries + sum_j(T_revision_processing + T_method_update_or_rebuild + T_revision_queries)`. Query-only latency is reported separately and is never a lifecycle speedup. New ratio direction: **baseline / DART-EV** (larger favors DART-EV). Upstream observation acquisition and raw input loading are excluded by default.

## Historical unequal-service labels (do not republish as speedups)

Retained for transparency in `HISTORICAL_UNEQUAL_SERVICE`:

- Restricted 300 s component diagnostic: repair+queries 23.41 ms vs demand-driven labels 209.68 ms (indicative ~8.96× with mismatched witness contract); forward setup+thresholds 894.61 ms; five extra known-charge calls 476.33 ms; discovery/field/mapping 19.13 ms.
- 600 s component diagnostic: repair+queries 462.44 ms vs demand-driven labels 3274.39 ms (~7.1×, component-only).
- Banned headlines: **0.32 ms vs 1371 ms** and **1.7 ms vs 38.8 s**.
- Historical fresh-sequence ratios vs rebuild (secondary): ~0.86…8.08, median ~4.39, wins 5/8 — not proof of general speedup.
- Frozen 1.5× full-pipeline goal: local ratio 1.02 [0.85, 94.80] — **missed**.

## Origins, horizons, diversity

Origins are sampled from the legal passenger footprint (finite optimistic free-flow bound to a station; 6,188 edges on Casablanca) by the `optimistic_quartiles` rule with seed `20261204`. Each origin count rebuilds its own request graph via a shallow topology copy whose `origins` list registers the necessary `start:` moves (the locked Footprint indexes start arcs only for that list). The eight sealed release origins remain a named subset. Counts: 1/2/4/8/16/32/64.

Preflight (development field, issue 900 s, release caps): all 1–64 origins at 300 s / 5 s complete; 1/8/16 at 600 s / 5 s complete; 300 s / 2 s (1 origin) completes; **600 s / 2 s, 1200 s / 5 s and 1800 s / 5 s hit `resource_limit`** — measured failures to complete, not unreachable stations. Planned 24 independent synthetic-demand clusters across normal/rush and the revision kinds listed in the protocol (empty control, scheduled corridor restriction/reopening, recent-observation revision, broad change, local exposed edit, no-op). Process repeats and battery levels are not independent clusters.

## Second network

**Blocked:** no second licensed network with matched forecast, station eligibility and geometry is available. Casablanca topology-based sensitivity substitutes; the blocker is recorded.

## Literature notes

Overlapping vs different objectives for published methods are recorded in `docs/literature_and_novelty.md`. No state-of-the-art or first-ever novelty claim is made here.

## Gate for Step 7 (closed)

Adapters demonstrably return equivalent output under `tests/test_service_adapters.py`, timing boundaries are machine-readable, the workload plan and resource budget were frozen before confirmatory runs, and original unfair comparisons are labeled. Step 7 ran the sealed job list without protocol retuning from observed performance; see `results/source/fair_campaign/` and the fair-campaign receipt.
