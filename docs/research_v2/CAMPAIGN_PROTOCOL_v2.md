# Confirmatory campaign protocol — `confirmatory-v2`

**Status:** `PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH`  
**STEP:** 14R-H (protocol freeze only)  
**Machine config:** `configs/confirmatory_campaign_v2.yaml`  
**Timing contract:** `dart-ev-timing-v2`  
**Gate context:** G2=`ITERATE` (v2), G3/G4=`ITERATE` (v2), 11B=`NOT_AUTHORIZED`  
**Parent:** `confirmatory-v1` remains **DEFERRED / unchanged** (not executed; not replaced as historical freeze)

## Intent

Produce Gate **G5**-ready evidence for the **validated 14R methodology** under honest ITERATE scope:

1. Certificate correctness (evidence + oracle when tractable).
2. Equal-service complexity / early-decision characterization (KC / tolerance / caps).
3. Seeded dynamic reuse vs cold static certified ablation.
4. Holdouts on `synthetic_external_v1` and local Casablanca **neighborhood**.

This is **not** a performance-GO campaign. Exact-mode certified speedup over demand/selective is **forbidden** as a success condition while G2/G3/G4 remain ITERATE.

## Methodological alignment (post-14R)

| 14R advance | Confirmatory-v2 requirement |
|---|---|
| 14R-A timing/identity | `dart-ev-timing-v2`; identity schema 2; oracle outside timers |
| 14R-B implicit model | Casablanca neighborhood via `solve_model` / implicit methods |
| 14R-C incr + certdir | `cert-chrono-full/incr`, `cert-certdir-incr` ablations |
| 14R-D/D1 evidence checker | Evidence verification inside service totals; oracle outside |
| 14R-E seeded reuse | `cert-dynamic` vs `cert-static`; survival metrics |
| 14R-F local Casablanca | `casablanca_local` neighborhood; no download |
| 14R-G revised pilots | Independent **15xxx** holdout seeds; larger than tiny-only |

## Pre-registered research questions

| ID | Question | Panel |
|---|---|---|
| RQ1 | Evidence/oracle certificate validity on holdouts? | A, D |
| RQ2 | Equal-service materialization/time/memory characterization? | B |
| RQ2b | Useful early KC / tolerance / capped decisions? | B |
| RQ3 | Seeded dynamic reuse vs static cert on lifecycle T_M? | C |
| RQ4 | Where certified methods win/lose vs strong baselines? | B, C |
| RQ5 | Hold on external synthetic + Casablanca neighborhood? | D, E |
| RQ6 | Outage resilience | **Deferred to STEP 15** |

## Design (not tiny-only)

Staged panels A→E. Seeds **15xxx** are disjoint from revised pilots (14001–142xx) and confirmatory-v1 (14xxx).

| Panel | Focus | Est. jobs (upper) |
|---|---|---|
| A correctness | Holdout sandwich; sources {0,1} | ~400 |
| B static | Medium graphs; 3 timing repeats; 14R cert methods | ~900 |
| C dynamic | Revisions {1,5,10,25}; origin diversification required | ~576 |
| D external | `synthetic_external_v1` | ~15 |
| E Casablanca neighborhood | Local resolve; implicit cert | 0 or ~12 |

**Out of scope without new auth:** city-scale Casablanca, InTAS/MoST/BNetzA download, 11B controller, confirmatory-v1 execution, inactive-state GC.

## Resource budget

| Resource | Cap |
|---|---|
| Wall-clock (synthetic-only) | ≤ 2 h |
| Wall-clock (+ Casablanca neighborhood) | ≤ 3 h |
| Disk under campaign root | ≤ 300 MB |
| Parallelism | 1 worker |
| Downloads / paid APIs | **None** |
| Estimated jobs | ≤ ~1891 synthetic; +12 if neighborhood available |

## Runner design

See `docs/research_v2/CONFIRMATORY_V2_RUNNER.md`. Module `dart_ev.certified.confirmatory_v2` **refuses** launch until approval. Reuses revised-pilot helpers; does not rewrite historical deposits.

## Protocol checksum

Canonical SHA-256 of `configs/confirmatory_campaign_v2.yaml` bytes is deposited at freeze under `results/v2/confirmatory/confirmatory-v2/protocol.sha256`. Amendments require a new checksum + amendment file.

## Implementation commit

Recorded in `STATUS.md` / approval doc at the 14R-H freeze commit on `research/dart-ev-cert-14r`. Launch runners must pin that commit (or a documented amendment commit).

## Amendments

Any change to seeds, panels, caps, timing contract, or inclusion rules after freeze requires `docs/research_v2/CAMPAIGN_PROTOCOL_v2_amendment_NN.md` and a new subdirectory or amended campaign id — never silent retuning from observed outcomes.

## Approval / execution

See `docs/research_v2/CAMPAIGN_APPROVAL_v2.md`. **Do not execute** until the user explicitly approves this budget (or an amended one). STEP 14R-H stops at protocol freeze.
