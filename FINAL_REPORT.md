# DART-EV final evidence report (review revision campaign)

**Manuscript status:** `paper/MANUSCRIPT.tex` / `.pdf` are **not updated** and may be stale. Authoritative numbers live in `results/RESULTS.md`, `results/source/validated_claims.json`, and the verification receipts below.

**Campaign verdict:** `EXACT_METHOD_CONDITIONAL_BENEFIT`  
**Physical validation:** completed (both ranks + near-deadline); not field safety.  
**Observed-data scope:** aggregate plausibility only; no local field calibration.

## Method (finite model)

DART-EV maintains a compressed exact index of minimum starting-charge thresholds for distinct charging sites under a fixed finite time-state graph with signed Wh samples, intermediate reserve, and causal forecast revision. Exactness is verified against independent per-site direct inverses (Step 4). Equal-service adapters (Step 6) make lifecycle comparisons fair.

## Corrected historical results (unchanged deposits)

| Endpoint | Evidence |
|---|---|
| Units | Geographic decisive exports corrected to Wh (`*_wh.json`); originals byte-identical (R1) |
| 144 matched routes | Arrival MAE 248.5→30 s; margin 815→51.6 Wh; joint 80/2/62/0 (2 FP one draw) |
| 16 fresh selected (rank-1) | MedAE 26 s / 51 Wh; joint 8/0/8/0 |
| Historical 1.5× goal | **Missed** (1.02 [0.85, 94.80]) — retained |
| Menu (corrected) | Physical-sequence repricing; refreshed 0 misses on diagnostic; static misses labeled |

## Fair confirmatory workloads (Step 7)

- 108 sealed jobs / 105 ok / 3 resource_limit / 0 mismatches  
- Lifecycle vs demand-driven median ratio **1.239** (p90 1.360, 24/24 wins)  
- vs forward **2.119**; vs rebuild **~1.000** (near parity)  
- Traffic label: scenario clusters on shared historical-motion model  
- Receipt: `results/verification/fair_campaign_receipt.json`

## Physical validation (Step 8)

- 36/36 valid; rank sites distinct; 36 raw readbacks  
- Rank1 MedAE 29.5 s / 31.1 Wh; joint 8/0/4/0; FP/(TP+FP)=0  
- Rank2 MedAE 63.0 s / 53.4 Wh; joint 4/4/4/0; FP/(TP+FP)=**0.5** (reported)  
- Deadline stress: 8 predicted late, 6 actual late  
- Reserve buffer: **deferred**  
- Receipt: `results/verification/step8_physical_receipt.json`

## Evidence accessibility (Step 9)

- Compact git deposit + `replication_bundle.json`  
- Local-only raw ZIPs with member checksums (`restore_local_archives.py verify`)  
- No Zenodo/DOI claimed; software LICENSE decision still required  

## Negative / missing / capped endpoints

- Missed 1.5× full-pipeline goal  
- 3 expected resource-limit horizon jobs  
- Rank-2 false-feasible rate on Step 8 panel  
- Second network blocked  
- Public CI green pending researcher-authorized push  
- No certified operational safety claim from simulation  

## Reviewer requirement map (R1–R8 / P0–P1)

See `docs/review_action_matrix.md`. R8 remains researcher action (DTA dates). Public CI and LICENSE/public raw deposit remain permission blockers, not silent successes.

## Active presentation set

Exactly 6 main PNGs, 3 supplementary PNGs, 4 main Markdown tables, 3 supplementary tables under `results/figures` and `results/tables`. Pre-rebuild visuals archived locally under `%LOCALAPPDATA%/DART-EV-archives/review-revision-step10/pre-rebuild-visuals`.
