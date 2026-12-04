# Step 7 scientific conclusion (sealed fair campaign)

**Verdict:** `EXACT_METHOD_CONDITIONAL_BENEFIT`

**Evidence:** `rows.json`, `summary.json`, `results/verification/fair_campaign_receipt.json`. Protocol lock `configs/review_benchmark.lock.json` verified at run start (`sealed_utc` 2026-12-04T15:54:07Z). Ratio direction: baseline / DART-EV (larger favors DART-EV).

## Accounting

- Jobs: 108 sealed / 105 ok / 3 `resource_limit` (600 s/2 s, 1200 s/5 s, 1800 s/5 s) / 0 exact-output mismatches.
- Traffic independence label: **scenario clusters on a shared historical-motion model**, not 24 independent SUMO demand draws.
- Lifecycle accounting: cold graph build charged equally to every method; revision discovery shared to on-demand as mean(repair, rebuild); each method pays its own solver prep + queries. Service-only totals are reported separately.

## Where indexing helps

- **End-to-end lifecycle vs demand-driven** (primary): median ratio **1.239**, p90 **1.360**, wins **24/24** on the 24 sealed clusters.
- **Lifecycle vs forward**: median ratio **2.119**, p90 **2.709**, wins **24/24**.
- **Shared-graph cold query-only** (secondary, not a lifecycle claim): index top-k queries are orders of magnitude faster than demand-driven/forward on the same prebuilt graph (e.g. 8–64 origins at 300 s/5 s); all-site storage truncated to k is near parity with top-k query time.
- **Long revision sequences** (100 revisions, 4 origins): repair update total median **1294 ms** vs rebuild **4340 ms** (ratio ≈ **3.36**); threshold spot-checks 0 mismatches; state count stable on this panel.
- **Menus (corrected physical replay):** refreshed menus at L2/L3/L5/L10 have **0 miss cells**; static menus retain **8 miss cells** per limit on this 8-origin confirmatory subset. Gap-first median **4.9 Wh** (max 75.2 Wh) — do not treat gaps below predictor error as proven physical benefit.
- Break-even vs demand/forward is **observed** at cluster lifecycle totals (all 24 clusters favor the maintained index). Exact minimum query-batch break-even is **not** inferred from sparse cadence.

## Where indexing does not establish a clear gain

- **Lifecycle vs full rebuild:** near parity (median ratio **1.000**, 13 wins / 11 losses). Cold construction dominates many clusters; repair is not a general rebuild replacement on this panel's lifecycle totals.
- Historical frozen **1.5×** full-pipeline goal remains **missed** (1.02 [0.85, 94.80]) and is retained.
- **Second network:** blocked (no licensed matched network).
- Resource limits at long horizons are measured failures to complete, not unreachable sites.

## Scope sentence

Conditional lifecycle benefit against strong on-demand exact methods holds on this sealed Casablanca scenario panel under equal-service adapters; it is not a general real-time speedup claim, and shared-graph query-only ratios must not be mixed with lifecycle totals.
