# Baseline-corrected reporting (STEP 01)

Generated UTC: `2026-12-12T23:24:45Z`
Source rows SHA-256: `58769bc51a11f1636bf88b87064a9d59fef5e7810d7264385052b5745472dacc`
Source summary SHA-256: `c8ab8883c45194b5ce80bde41775726cab3cea296064fd5ff8b44a1604ff9d1a`

## 01A — Compression by horizon (k = 2)

### Principal panel (300 s, 5 s step)

| S | Rows | Placements | Median reduction | Lk median | La median | Hypothetical added |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 6 | 2 | 0.00% | 23384.0 | 23384.0 | 0 |
| 10 | 6 | 2 | 14.76% | 85582.5 | 100544.5 | 7 |
| 25 | 6 | 2 | 37.97% | 157835.0 | 254457.0 | 22 |
| 50 | 6 | 2 | 63.56% | 205469.5 | 563926.0 | 47 |
| 100 | 6 | 2 | 78.76% | 241993.0 | 1139494.0 | 97 |

### Sensitivity panel (600 s)

| S | Rows | Placements | Median reduction | Lk median | La median |
| --- | --- | --- | --- | --- | --- |
| 3 | 3 | 1 | 0.0135% | 436409 | 436468 |
| 25 | 3 | 1 | 78.6986% | 864247 | 4057236 |

### Old (mixed) vs corrected

| S | Sealed n | Sealed reduction | Corrected 300s n | Corrected 300s reduction | Corrected 600s n | Corrected 600s reduction |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 9 | 0.0 | 6 | 0.0 | 3 | 0.000135 |
| 10 | 6 | 0.14756950000000002 | 6 | 0.14756950000000002 | None | None |
| 25 | 9 | 0.379991 | 6 | 0.3797185 | 3 | 0.786986 |
| 50 | 6 | 0.6356445 | 6 | 0.6356445 | None | None |
| 100 | 6 | 0.7876315 | 6 | 0.7876315 | None | None |

## 01B — Origin-scaling audit

- Demand timings: **REQUIRES_RERUN**
- Index timings: **USABLE**
- Historical threshold comparisons executed in deposit: **0**

origin_scaling_job previously set demand_prep_query_ms = wall(prep+query) + _prep_ms, double-counting ExactAdapter preparation. Deposited demand_prep_query_ms / demand_standalone_ms cannot be corrected from compact records (no separate prep/query components were stored).

## 01C — Multi-k evidence

Available k values in deposits: [1, 2, 3, 5, 10, 25]

See `multi_k_analysis.json` for per-horizon / per-S / per-k medians.
Per-state identity `L_k = Σ min(k,S_x)` is **not** verifiable from compact deposits.

## Manuscript quarantine

Issues flagged: 11 (see `manuscript_correction_register.json`). Manuscript not rewritten.

## Job completion wording

All 114 jobs completed, with zero mismatches in the executed comparisons recorded on compression, lifecycle and long-revision jobs. Origin-scaling jobs completed but historically did not record threshold equality comparisons.

