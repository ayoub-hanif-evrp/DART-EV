# Manuscript handoff

Use this note with the figures and tables in this folder. The scientific text of the repository manuscript draft was not rewritten. Its historical figure files were moved to `paper/manuscript_draft_figures/` so that draft still resolves the images named in its captions.

The final scientific revision report is `flagship/final_revision/SCIENTIFIC_REPORT.md`. Historical timing deposits were not rerun. Repair remains 18.462 s, reconstruction remains 20.154 s, and the paired median ratio remains 1.065.

## Setting

Central Casablanca, 6,268 analysed roads, three curated charging-access proxies, vehicle capacity 26,800 Wh, reserve 1,340 Wh. Larger inventories add hypothetical geometry-only sites. Traffic and battery traces are simulated.

The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, revisions and later queries.

Machine observed in the revision: Windows 11, CPython 3.12.10, Intel Core i7-13700, 16 cores, 24 logical processors, SUMO 1.28.0.

## Recommended use

Prefer F01, F03, F04, F06, F08, F09, F10, F11, F13, F14 and F16 for the main paper. Use F02 only as a method illustration. Use F05 and F07 where the revision mechanism or departure-energy curve is needed. Keep F12, F15, 25-site timing, block ratios and the 100-revision workloads in the supplement unless the text needs them. The later experimental analysis is `FINAL_SCIENTIFIC_HANDOFF.md`.

## Main findings

- Exact two-site labels matched complete-site witnesses on 48 origin-condition cases.
- Independent reconstruction and raw-sample certificates passed on 432 of 432 matched timing configurations, including inventories of 3 and 25 sites.
- At 300 s, finite first ranks on the combined 64 origin-condition cases are 63, 61 and 48 at 1, 2 and 5 s. Finite second ranks are 21, 13 and 5.
- Of 21 second ranks that exist at 1 s, 16 are lost at 5 s.
- Time-only and full-battery destination sets agree on all 192 origin-condition-resolution observations.
- Combined second-site counts at 1,742 / 1,800 / 1,900 / 2,000 / 26,800 Wh are 0/0/0, 4/4/2, 12/9/4, 19/13/5 and 21/13/5 at 1, 2 and 5 s.
- Original direct +50 Wh simulation: 14 of 91 sealed routes miss the reserve, all in rush hour. Normal traffic: 0 of 46. Rush hour: 14 of 45.
- Original common energy at the second-site threshold plus 50 Wh: 32 of 43 pairs pass on both routes; 8 only first, 3 only second, 0 neither. Derived both-pass counts at 0, 25, 50, 100 and 150 Wh are 23, 25, 32, 41 and 43.
- Original second-site gaps: 22 normal pairs, median 229.3 Wh; 21 rush-hour pairs, median 237.2 Wh; 43 combined pairs, median 237.2 Wh.
- Ten new independent realizations per condition show that the original reserve and common-charge counts are one held-out draw. Normal +50 Wh reserve failures range from 0 to 26 of 46. Direct both-pass counts also vary widely. Report realization-level summaries; do not pool routes as independent replications.
- The four original rush-hour ranking reversals, at gaps 20.4, 47.3, 64.7 and 67.2 Wh, recur in every new realization. One additional reversal occurs at a 237.2 Wh gap.
- All 41 reversals among 430 complete pair-realizations share the predicted order Massira Corner then Afriquia Panoramique. Four pairs reverse in 10/10 realizations. One pair reverses in 1/10. One pair reverses in 0/10.
- Original direct +50 Wh joint success is 100.00% normal and 47.62% rush hour. The ten later realizations average 52.73% and 64.76%. The realization-level difference is +12.03 percentage points, with 95% interval −14.55 to +37.01. The evidence does not support a consistent traffic-condition ordering.
- On 31 lost ranks, grouped rounding reduces the median penalty from 100.0186 s to 10.6497 s, an 89.35% reduction of the unrounded medians. This remains a fixed-route diagnostic.
- Three-site matched timing completed 288 of 288 lifecycles. At 5 s and eight queries, selective demand / repair is 1.640.
- The optional 25-site panel also completed 288 of 288 lifecycles. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.
- On the constant 32-origin graph, maintained demand / repair is 2.059 only at 32 queried origins. At one queried origin, maintained demand is faster in every block. At two queried origins, repair is slower in median and wins one of four blocks against each demand baseline.
- Forecast lookups stay in one bin on all 53 audited 300 s routes. At 600 s, 63 of 91 routes use more than one bin, and 36 of those change a movement cost.
- Label reduction at 100 sites is 74.38% on the inventory panel. Working-set reduction at the same site count and seed 2026120401 is 15.47%. These are different measurements.
- The 6.239 rebuild / repair ratio applies only to the high-change local 100-revision workload.
- Mixed-workload timings remain repair 18.462 s, reconstruction 20.154 s, paired median ratio 1.065.

## Mapping from earlier figure names

| Earlier name | Current asset |
| --- | --- |
| Study-area map | F01 |
| Rank availability by grid | F08 |
| Common-energy pairs | F10 |
| Three-site timing ratios | F06 |
| Query-volume ratios | F04 |
| Label and working-set efficiency | F03 and S02 |
| Route error | F09 |
| Rank loss | S05 |
| Forecast bins | S06 |
| 25-site timing ratios | S08 |
| Local 100-revision repair | S10 |
| Second-site energy gap | F11 |
| Gap and ranking reversals | F12 |
| Realization common charge | F13 |
| Energy and resolution accessibility | F14 |
| Rounding diagnostic | F15 |
| Systematic ranking reversals | F16 |
| Draft manuscript Fig. historical accessibility | `paper/manuscript_draft_figures/` |

## New measurements and reanalysis

Reanalyzed from archived rows: second-site gaps, common-charge margins, 192-row accessibility, and the original 43-pair classifications.

Newly measured: 432-configuration correctness validation, ten traffic realizations per condition, and the fixed-route rounding diagnostic.

The original held-out SUMO experiment remains a separate deposit.

## Limitations

Simulation checks prescribed routes. A failed witness does not prove that no other path is feasible. Absolute repair cost at 1 s is much higher than at 5 s. Second-rank availability at 5 s is sparse. Hypothetical sites are not field-validated chargers. Analytical energy estimates can miss a deadline failure. The rounding study does not rewrite the graph. No separate Ingolstadt performance comparison is included, because the stored evidence does not support a matched timing panel for that network. No second city was added in this revision.

## Files

- Figures: `figures/main/F01`–`F14` and `F16_systematic_reversals`, `figures/supplementary/S01`–`S10` and `F15_rounding_penalties`
- Analysis handoff: `FINAL_SCIENTIFIC_HANDOFF.md`
- Tables: `tables/main/`, `tables/supplementary/`, `tables/Manuscript_Tables.docx`
- Captions: `CAPTIONS.md`
- Sources: `source_data/`, `CLAIM_SOURCES.csv`
- Measurements: `flagship/` working deposits, including `flagship/final_revision/`
- Future dataset staging: `dataset_update_final_revision/`
