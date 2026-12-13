# PILOT_PROTOCOL_v2 — Revised scientific pilots (STEP 14R-G)

**Status:** `frozen`  
**Campaign id:** `cert-revised-pilot-v2`  
**Config:** `configs/cert_revised_pilot_v2.yaml`  
**Timing contract:** `dart-ev-timing-v2` (`src/dart_ev/certified/timing_contract.py`)  
**Parent pilots (historical, not rewritten):** `cert-static-pilot-v1`, `cert-dynamic-pilot-v1`

## Primary question

After 14R-A–F repairs (identity/timing, implicit model, incremental bounds, evidence checker, seeded dynamic reuse, local Casablanca neighborhood), does certified adaptive refinement show a **meaningful scientific advance** under equal-service timing versus strong matched baselines?

## Non-claims / bans

- No mandatory exact-mode speedup over demand-driven.
- No city-scale Casablanca campaign; neighborhood smoke only.
- No InTAS / MoST / BNetzA download.
- No confirmatory-v1 execution; confirmatory-v2 is STEP 14R-H (separate).
- Do not rewrite historical `results/v2/{static,dynamic}_pilot/` deposits.

## Equal-service timing

| Bucket | Inside method timer? |
|---|---|
| Graph / topology build | **No** (`graph_build_ms` separate) |
| Method prep / cold build | Yes (`method_prep_ms` / `B_ms`) |
| Query / refine | Yes (`query_ms` / `Q_ms`) |
| Certificate serialize | Yes for cert methods (`cert_serialize_ms`) |
| Evidence checker | Yes for cert methods (`checker_ms`) |
| Oracle / `full_direct` validation | **No** (`oracle_validation_ms`) |
| Service total | `total_service_ms = prep + query + serialize + checker` |
| Solver-only | `total_solver_ms = prep + query` (ablation) |

Statistics: conventional median; paired ratios as `baseline_elapsed / method_elapsed` when both finite; preserve all rows including losses.

## Instance panels

| Panel | Content |
|---|---|
| A | Tiny exhaustive synthetic DAGs; exact / KC / tolerance; oracle + evidence |
| B | Medium structured synthetics; resource-capped cert probes; site_time ablation |
| C | Non-repeating revisions; lifecycle `T_M`; repeated-query fraction **implemented** with origin diversification |
| D | `synthetic_external_v1` (`SYNTHETIC_STRESS`) hold — not a city |
| E | Local Casablanca **neighborhood** via `casablanca_local` (no download) |

Independent city networks (InTAS/MoST): `PENDING_USER_DOWNLOAD_AUTH` — recorded, not fabricated.

## Matched baselines

- `index-topk` (DART-EV Index)
- `demand-driven` (DemandDrivenBackward)
- `selective-demand` (SelectiveDemandCache)
- `snapshot-cache` (BoundedSnapshotCache; dynamic panel)
- `forward` (ForwardModel; tiny panel)
- `cert-chrono-full` / `cert-chrono-incr` / `cert-certdir-incr` / `cert-site_time-incr`
- `cert-static` / `cert-dynamic` (lifecycle)
- `cert-implicit-*` (Casablanca neighborhood only)

## Gate reevaluation

Deposit `docs/research_v2/G2_DECISION_v2.md` and `G3G4_DECISION_v2.md`. Historical G2/G3G4 files remain audit artifacts. Do not force GO; prefer ITERATE / NO_GO_NARROW when evidence is weak.

## Amendment rule

Changing seeds, methods, timing buckets, or panels requires a new campaign id and ledger amendment. Do not silently edit this freeze after execution.
