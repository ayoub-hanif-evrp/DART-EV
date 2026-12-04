# Package 2 scientific conclusion (corrected timing)

**Verdict:** `EXACT_METHOD_DEMONSTRATED_CONDITIONAL_BENEFIT`

**Evidence:** `rows.json`, `summary.json`, `results/verification/package2_campaign_receipt.json`.  
**Protocol/lock:** `configs/package2_corrected_campaign.yaml` / `.lock.json` (sealed `2026-12-04T20:41:07Z` before outcomes).  
**Timing contract:** `package1-corrected-v1` (independent lifecycles; maintained Index queries; no imputed on-demand update cost).  
**Ratio direction:** baseline / DART-EV (larger favors DART-EV).

## Accounting

- Jobs: **114** planned / **114** ok / **0** resource_limit / **0** exact-output mismatches.
- Traffic label: **scenario clusters on a shared historical-motion model**, not independent SUMO draws.
- Step 7 ratios 1.239× / 2.119× remain **INVALID as equal-service evidence**.
- Historical **1.5×** goal miss `1.02 [0.85, 94.80]` retained separately.

## Where compression helps

Hypothetical geometry-only sites (not field-validated chargers). Label reduction `1 - L_topk/L_allsite` at **k=2**:

| Nominal S | Median label reduction | Median effective S_x (all-site) |
| --- | ---: | ---: |
| 3 (real approaches) | 0.000 | 1 |
| 10 | 0.148 | 1 |
| 25 | 0.380 | 2 |
| 50 | 0.636 | 4 |
| 100 | 0.788 | 6 |

At Casablanca’s three real approaches, k=2 does not truncate labels in practice (S_x median 1). Compression becomes material as nominal S grows, but **effective reachable site counts stay far below S** — do not claim total-memory savings equal to the label-reduction fraction. Local repairs remain cheap vs broad edits on both top-k and all-site indexes.

## Where repair / indexing helps

- **Lifecycle vs demand-driven** (primary, corrected): median ratio **1.763**, p90 **2.868**, wins **46/48**.
- **Lifecycle vs forward** (secondary): median **3.271**, p90 **7.504**, wins **47/48**.
- **100-revision update-only** (4 workloads × 3 reps):
  - sparse local U1: rebuild/repair ≈ **5.06**
  - larger exposed U2: ≈ **4.27**
  - reopen/noop cycle: ≈ **3.56**
  - mixed local/broad: ≈ **1.04** (near parity when broad revisions dominate)

## Where indexing does not establish a clear gain

- **Short scenario lifecycles vs compressed rebuild:** median ratio **0.860** (rebuild often faster; cold construction dominates; only 10/48 wins for repair).
- **Short lifecycles vs maintained all-site (S=3):** median **0.812** — with three sites, compression isolation is weak.
- **Cold one-shot origin builds at 300 s/5 s:** demand-driven standalone can be faster than index cold+query for 1–8 origins; advantage appears mainly at larger graphs / 600 s horizon cells.
- Break-even vs rebuild observed in only **10/48** short designs; vs demand in **46/48**.

## Scope sentence

Under corrected equal-service timing, distinct-site compression shows clear **label** reduction when many sites are modeled, and maintained top-k shows a **conditional lifecycle advantage** against demand-driven/forward on this Casablanca scenario panel. Repair dominates rebuild on long sparse-update sequences, not on short cold-dominated clusters. Not a general real-time or field-safety claim.
