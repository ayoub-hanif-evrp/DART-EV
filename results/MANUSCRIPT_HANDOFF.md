# Manuscript handoff

Use this note with the figures and tables in this folder. The scientific text of the repository manuscript draft was not rewritten. Its historical figure files were moved to `paper/manuscript_draft_figures/` so that draft still resolves the images named in its captions.

## Setting

Central Casablanca, 6,268 analysed roads, three curated charging-access proxies, vehicle capacity 26,800 Wh, reserve 1,340 Wh. Larger inventories add hypothetical geometry-only sites. Traffic and battery traces are simulated.

The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, revisions and later queries.

## Recommended use

Prefer F01, F03, F04, F06, F08, F09 and F10 for the main paper. Use F02 only as a method illustration. Use F05 and F07 where the revision mechanism or departure-energy curve is needed. Keep 25-site timing, block ratios and the 100-revision workloads in the supplement unless the text needs them.

## Main findings

- Exact two-site labels matched complete-site witnesses on 48 origin-condition cases.
- At 300 s, finite first ranks on the combined 64 origin-condition cases are 63, 61 and 48 at 1, 2 and 5 s. Finite second ranks are 21, 13 and 5.
- Of 21 second ranks that exist at 1 s, 16 are lost at 5 s.
- Direct +50 Wh simulation: 14 of 91 sealed routes miss the reserve, all in rush hour. Normal traffic: 0 of 46. Rush hour: 14 of 45.
- Common energy at the second-site threshold plus 50 Wh: 32 of 43 pairs pass on both routes; 8 only first, 3 only second, 0 neither. Derived both-pass counts at 0, 25, 50, 100 and 150 Wh are 23, 25, 32, 41 and 43.
- Three-site matched timing completed 288 of 288 lifecycles. At 5 s and eight queries, selective demand / repair is 1.640.
- The optional 25-site panel also completed 288 of 288 lifecycles. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.
- On the constant 32-origin graph, maintained demand / repair is 2.059 only at 32 queried origins. At one queried origin, maintained demand is faster in every block. At two queried origins, repair is slower in median and wins one of four blocks against each demand baseline.
- Forecast lookups stay in one bin on all 53 audited 300 s routes. At 600 s, 63 of 91 routes use more than one bin, and 36 of those change a movement cost.
- Label reduction at 100 sites is 74.38% on the inventory panel. Working-set reduction at the same site count and seed 2026120401 is 15.47%. These are different measurements.
- The 6.239 rebuild / repair ratio applies only to the high-change local 100-revision workload.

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
| Draft manuscript Fig. historical accessibility | `paper/manuscript_draft_figures/` |

## Limitations

Simulation checks prescribed routes. Four rush-hour pairs reverse the simulated energy order even though the model still ranks the first site below the second. Absolute repair cost at 1 s is much higher than at 5 s. Second-rank availability at 5 s is sparse. Hypothetical sites are not field-validated chargers. No separate Ingolstadt performance comparison is included, because the stored evidence does not support a matched timing panel for that network.

## Files

- Figures: `figures/main/F01`–`F10`, `figures/supplementary/S01`–`S10`
- Tables: `tables/main/`, `tables/supplementary/`, `tables/Manuscript_Tables.docx`
- Captions: `CAPTIONS.md`
- Sources: `source_data/`, `CLAIM_SOURCES.csv`
- Measurements: `flagship/` working deposits for the matched timing, simulation and inventory studies
