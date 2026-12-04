# Timing-contract correction (Package 1)

**Status:** corrected software + regressions; confirmatory retiming deferred to Package 2.  
**Base revision:** `5a1a92b3890882e51b2dbb9413aa6b365d9601ce`  
**Amendment:** `results/verification/fair_campaign_timing_amendment.json`

## Invalidated equal-service ratios

The sealed fair-campaign lifecycle medians **1.239×** (vs demand-driven) and **2.119×** (vs forward) are **INVALID as equal-service performance evidence**. The 108 raw jobs and receipt remain historical evidence of the prior (defective) measurement. The missed historical **1.5×** goal `1.02 [0.85, 94.80]` is retained.

## Defects fixed

| ID | Defect | Fix |
| --- | --- | --- |
| A | Two `OnlineIndex` cold builds charged as one shared graph build | Independent lifecycle per method; prepared-graph jobs use `build_graph_only` (no Index) |
| B | `query_all` constructed a fresh `Index` instead of reading maintained labels | `ExactAdapter.wrap_index` queries the same maintained instance |
| C | Demand/forward charged `mean(repair, rebuild)` imputed update cost | On-demand pays real graph-only expand/compile each phase |
| D | Forward always built witnesses then discarded them; sweep only on forward | `rank_thresholds(..., witnesses=False)`; same battery levels for every method |

## Ratio direction

Always **baseline elapsed / DART-EV elapsed**. Absolute times and component breakdowns are recorded; query-only ratios are never lifecycle headlines.

## Gate

No confirmatory timing campaign until Package 1 tests pass. Package 2 freezes a versioned amendment/lock before observing outcomes.
