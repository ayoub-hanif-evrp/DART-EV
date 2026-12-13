# Confirmatory campaign protocol — `confirmatory-v1`

**Status:** `PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH`  
**Machine config:** `configs/confirmatory_campaign_v1.yaml`  
**Gate context:** G2=`ITERATE`, G3/G4=`ITERATE`, 11B=`NOT_AUTHORIZED`  
**STEP:** 14A (protocol freeze). Execution (14B+) requires explicit user approval.

## Intent

Produce Gate **G5**-ready evidence under honest scope: correctness first; complexity/timing/memory as characterization. Certified exact-mode speedups over demand/selective are **not** mandatory success conditions (pilots already suggest they may lose).

## Pre-registered research questions

| ID | Question | Primary evidence panel |
|---|---|---|
| RQ1 | Certified bounds / exact / known-charge valid vs independent oracle? | A |
| RQ2 | Materialization, movements, time, memory at equal service? | B, D, memory subsample |
| RQ3 | Reuse under non-repeating revisions? | C |
| RQ4 | Where cert/incremental beats or loses strong baselines? | B, C |
| RQ5 | Hold on `synthetic_external_v1` (+ Casablanca if env)? | E, F |
| RQ6 | Outage resilience practicality | **Deferred to STEP 15** |

## Design subset (not full Cartesian product)

Staged panels A→F as in the YAML. Disjoint confirmatory seeds (14xxx) from pilot seeds (9xxx/11xxx).

| Panel | Focus | Est. jobs |
|---|---|---|
| A correctness | Oracle + cert sandwich | ~240 |
| B static characterization | Exact/KC/tol + caps | ~1200 |
| C dynamic lifecycle | Non-repeating + methods | ~200 |
| D dense-site compression | S∈{3,10,25,50,100} | ~40 |
| E external synthetic | `synthetic_external_v1` | ~15 |
| F Casablanca | Env-gated; no download | 0 or ~12 |

**Networks in scope:** demo/synthetic DAGs, `synthetic_external_v1`, optional Casablanca via `DART_EV_TEST_NETWORK_JSON`.  
**Out of scope without new auth:** InTAS, MoST, BNetzA download, 11B controller, inactive-state GC.

## Baselines and ablations

Required: fine reference (when tractable), index-topk, demand-driven, selective-demand, snapshot-cache, cert-baseline, cert-site_time, cert-static, cert-dynamic.  
Compare exact outputs only to exact outputs. Unavailable numerical references ≠ successful equality checks.

## Metrics and failure treatment

See YAML `metrics` / `failure_treatment`. Isolated RSS only on a ≤24-job subsample. Report completion rates separately from paired ratios. No post-hoc cell dropping.

## Resource budget (estimate)

| Resource | Cap |
|---|---|
| Wall-clock (synthetic-only) | ≤ 1 h |
| Wall-clock (if Casablanca env present) | ≤ 4 h |
| Disk under campaign root | ≤ 200 MB |
| Parallelism | 1 worker |
| Downloads / paid APIs | **None** |
| Estimated jobs | ~1695 synthetic; +12 if Casablanca |

## Outputs

All under `results/v2/confirmatory/confirmatory-v1/` (noncolliding). SHA-256 manifest after execution. No overwrite of sealed `results/source/**` or prior pilot dirs.

## Amendments

Any change to seeds, panels, caps, or inclusion rules after freeze requires `docs/research_v2/CAMPAIGN_PROTOCOL_v1_amendment_NN.md` and a new subdirectory or amended campaign id — never silent retuning from observed outcomes.

## Approval

See `docs/research_v2/CAMPAIGN_APPROVAL.md`. Do not launch runners until the user explicitly approves this budget (or an amended one).
