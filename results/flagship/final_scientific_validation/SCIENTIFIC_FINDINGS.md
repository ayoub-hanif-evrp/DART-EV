# Final scientific validation findings

Campaign: `flagship-final-scientific-validation`.  
The central algorithm was not changed. Historical deposits were read and not rewritten.  
Origins and SUMO cases were frozen before the corresponding outcomes. The eight sensitivity origins were frozen from free-flow distance before any energy threshold was computed.

This revision corrects Experiment A. The first deposit built an all-site index and then read `Index.labels`, which returns only the best `k = 2` labels. A third energy-feasible site could therefore be counted as energy-infeasible. The corrected rows read the complete all-site label set. The superseded truncated rows are kept in `experiment_a_superseded_topk_truncation/`. Rank-1 and rank-2 thresholds did not change. The withdrawn claim is the earlier statement that a third site was excluded by energy at 900 s and 1,800 s.

Nominal Casablanca model used here: issue 900 s, 5 s grid, 0.1 Wh ticks, capacity 26,800 Wh, reserve 1,340 Wh, mass 1,015 kg, auxiliary 800 W, recuperation 0.65, three curated charging-site access proxies, placement seed 2026120401.

## 1. Mathematical exactness

Fresh 5 s thresholds for the earlier 32 block-origin positions at 300 s matched the deposited corrected ticks exactly: 0 mismatches. The corrected accessibility file remains the source for that panel. Rank thresholds are minimum starting charges inside the finite prediction model. They are not field measurements.

The corrected complete site sets were checked with the independent forward oracle on the same expanded graph. For every Experiment A origin, the set of sites reachable at capacity matched the complete label set, and each retained threshold was feasible at that charge and infeasible one tick below it: 0 disagreements.

Independent forward checks, reserve and recuperation tests, tie handling, graph edits, and repair tests in the selected correctness suite passed. A new regression builds three energy-feasible sites with `k = 2` and requires the full-site reader to return all three, while `Index.labels` still returns two.

## 2. When energy constraints matter

Time-only accessibility counts distinct access proxies reachable before the deadline, using topology, travel times, and terminal eligibility, and ignoring the battery. Full-battery energy accessibility is a different quantity and was not used as the time-only reference. Complete energy-feasible sets are the sites whose minimum starting charge is at most the stated charge. Rank-1 and rank-2 indicators use the two lowest thresholds and do not stand in for a third site.

### Earlier 32 positions, 300 s, three proxies

At a full or high charge, time and energy agree. All 32 positions have at least one time-reachable proxy under both normal and rush-hour traffic, and every time-reachable proxy is also energy-feasible at capacity. Only 2 of 32 positions have a second time-reachable proxy. No position has a third time-reachable proxy at 300 s.

Energy becomes decision-relevant near the reserve:

| Charge | Normal, at least one site | Rush hour, at least one site |
| --- | ---: | ---: |
| 1,340 Wh, the reserve | 0/32 | 0/32 |
| 1,500 Wh | 6/32 | 0/32 |
| 1,650 Wh | 18/32 | 14/32 |
| 1,742 Wh, 6.5% of capacity | 32/32 | 20/32 |
| 1,800 Wh | 32/32 | 32/32 |

The previously noted 6.5% comparison is confirmed in corrected watt-hour units: 1,742 Wh gives 32/32 under normal traffic and 20/32 under rush-hour traffic. A time-only rule would call all 32 positions reachable in both conditions. The extra charge needed for a second distinct proxy, where a second proxy exists, is 36.7 Wh under normal traffic and 63.4 Wh under rush-hour traffic. Those two positions are not a population estimate.

Above about 1.8 kWh, the 300 s decision on these positions is a travel-time decision. Between the reserve and about 1.8 kWh, the same deadline can produce different accessibility answers as charge changes, and rush hour shifts the charge at which the first proxy becomes feasible.

### Eight frozen origins, selected by free-flow distance

The earlier validation origins all lie within 118 s free-flow of the nearest proxy, so they were not used as the sensitivity panel. The frozen panel has two near origins, three intermediate origins, and three far origins. Free-flow time to the nearest proxy is at most 197 s on this network, so “far” means more than 150 s, not a site beyond the free-flow horizon.

At 300 s and the 5 s grid:

- Four origins have no time-reachable proxy under either traffic condition. Their inaccessibility is a deadline result, not an energy result.
- Four origins have one or two time-reachable proxies, and the energy-feasible set at capacity is the same as the time-only set.
- At 1,742 Wh, 4/4 of the time-reachable origins remain energy-feasible under normal traffic, and 3/4 under rush hour.

At 600 s, the four origins that were unreachable at 300 s become reachable. Their first thresholds lie between 1,715.1 Wh and 1,807.0 Wh under normal traffic, and between 1,775.8 Wh and 1,850.6 Wh under rush hour. At capacity, the energy-feasible set again equals the time-only set on all 16 origin-condition cases. A second site is not universal: one origin has only one time-reachable proxy under both conditions, and one rush-hour case has one proxy where the normal case has two.

At 900 s, 12 of 16 origin-condition cases have three time-reachable proxies. After the truncation correction, all 12 also have three energy-feasible proxies at capacity. The earlier statement that the third proxy was excluded by energy at capacity was the top-k truncation error. The third proxy is still energy-relevant below capacity. Its threshold on those 12 cases ranges from 2,206.8 Wh to 2,631.5 Wh, with median 2,352.6 Wh. The extra charge above the second-site threshold ranges from 330.5 Wh to 724.2 Wh, with median 475.1 Wh. At 2,200 Wh, none of those 12 cases has a third energy-feasible proxy. At 2,500 Wh, the third proxy is feasible in 6/6 normal cases and 5/6 rush-hour cases. At capacity, it is feasible in all 12.

The same capacity agreement holds on the earlier B00 origins under normal traffic: at 900 s, three of four origins have three time-reachable and three energy-feasible proxies; at 1,800 s, all four origins do. The third-site thresholds on that panel are 2,222.6 Wh to 2,440.1 Wh.

Longer deadlines do not uniformly raise an already finite threshold. On the earlier B00 origins, rank-1 thresholds at 600 s, 900 s, and 1,800 s equal the deposited 300 s values. One frozen rank-1 threshold fell by 1.0 Wh when the deadline increased from 300 s to 900 s, because a later path became admissible. A longer deadline can also make a previously unreachable rank finite, and it can make a third site reachable whose threshold is higher than the first two.

On this network and these three curated access proxies, a full battery does not create a capacity-level gap between time-only and energy-feasible site sets. Energy still changes the accessibility decision near the reserve, and it still excludes a third site at charges around 2.2 kWh even when that site is reachable before a 900 s deadline. The useful operating regime is therefore the charge range between the reserve and the highest site threshold that the deadline has made time-reachable, not the full-battery comparison alone.

## 3. Numerical discretization

The 1 s grid is a finer numerical reference, not physical ground truth. All 48 time-step builds and all 32 energy-quantization builds completed. No finer grid was replaced by a coarser one. The 1 s single-origin graphs had 12,222 to 162,937 states. Construction of one 1 s origin took up to 3.47 s. Reported peak memory is the process peak on Windows, which does not reset between builds.

Upward rounding adds numerical time. On reconstructed paths, median added time was about 20 s at 1 s, 37 s at 2 s, and 29 s at 5 s. That padding is not physical idle-energy consumption: energy samples use the unrounded movement duration.

Against the 1 s reference, with the 5 s model otherwise unchanged:

- The 2 s grid lost a reachable rank on 6 of 16 origin-condition pairs.
- The 5 s grid lost a reachable rank on 8 of 16 pairs.
- No coarser grid created a rank that the 1 s grid lacked.
- Where both grids retained the same rank, the median absolute threshold difference was 0 Wh. The largest retained-rank difference was 8.6 Wh at 2 s and 164.8 Wh at 5 s.
- Site identities did not change on retained ranks. Paths changed in 1 pair at 2 s and 3 pairs at 5 s.
- Predicted arrival times on retained ranks were later on the coarser grids, by a median of 16 s at 2 s and 25 s at 5 s.

The lost ranks are concentrated on far origins whose 1 s arrival is between 273 s and 299 s. On the 5 s grid those origins can expand to only the start state and report no site, while the 1 s grid still finds a path inside 300 s. The primary 5 s, 300 s accessibility counts are therefore sensitive for deadline-marginal origins. Errors did not have to fall monotonically in every path statistic, because a changed departure clock can change later traffic-dependent costs; the observed rank losses are nevertheless one-sided on this panel.

Energy quantization was recomputed from unrounded samples. Changing 0.1 Wh ticks to 1 Wh ticks changed no rank availability and no site identity. The median absolute threshold difference was 1.6 Wh and the maximum was 4.9 Wh.

Experiment B used the same 300 s horizon and the same eight origins. On that panel the deposited time-only counts never exceed two, so the later top-k truncation could not hide a third site. The rank and site-identity comparisons above remain the Experiment B evidence. Those rows were not recomputed in this correction.

Historical Supplementary Table 2 used a different configuration and remains historical. It is not a substitute for this current-model comparison.

## 4. Vehicle, reserve, and forecast sensitivity

Each static change used a new model instance. The nominal values were verified from the active configuration before the runs.

| Change | Median absolute threshold change | Maximum | Rank-count changes | Site-identity changes |
| --- | ---: | ---: | ---: | ---: |
| Mass +100 kg | 17.0 Wh | 44.9 Wh | 0 | 0 |
| Mass +200 kg | 34.3 Wh | 90.0 Wh | 0 | 0 |
| Auxiliary 400 W | 14.3 Wh | 25.1 Wh | 0 | 0 |
| Auxiliary 1,600 W | 27.9 Wh | 50.4 Wh | 0 | 0 |
| Recuperation 0.50 | 23.4 Wh | 96.0 Wh | 0 | 0 |
| Recuperation 0.80 | 23.5 Wh | 96.5 Wh | 0 | 0 |
| Forecast times × 1.10 | 9.3 Wh on retained ranks | 24.3 Wh | 4 of 16 | 0 |

Mass, auxiliary power, and recuperation changed thresholds but not the retained site identities or the number of finite ranks on this 300 s panel. The 10% slower forecast removed a rank in four cases because the longer predicted trip missed the deadline. On retained ranks its median threshold change was negative, about −9.3 Wh, so a slower prediction is not automatically a higher energy threshold.

Reserve changes are policy changes. Raising the reserve from 5% to 10% increased every finite threshold by 1,340 Wh. Lowering it to 3% decreased every finite threshold by 536 Wh. Site identities and rank counts were unchanged. At the same absolute charge of 1,742 Wh, the 10% reserve changed the rank-1 decision on 7 of 16 cases and the 3% reserve changed it on 1 of 16. At the same usable energy of 402 Wh above reserve, neither reserve change altered the rank-1 decision. Absolute state of charge and usable energy above reserve are therefore different comparisons.

Near 1,742 Wh, one auxiliary-power case, one recuperation case, and one slowed-forecast case also changed the rank-1 decision. Threshold stability and tied site identity should be reported separately; on this panel the site identities themselves did not change.

Experiment C is also a 300 s panel. Its deposited time-only counts never exceed two, so top-k truncation did not hide a third site. The rank comparisons above remain the Experiment C evidence. Those rows were not recomputed in this correction.

## 5. Simulated physical prediction accuracy

SUMO inputs were available. Sixteen cases were sealed before any probe outcome: the first four frozen origins, ranks 1 and 2, normal and rush hour. Rank 2 required a 600 s or 900 s deadline in 6 of 8 second-rank cases; that extension is part of the sealed record. Validation seeds were 691101 and 691105. Fitting seeds were not used. Each case was simulated at the predicted threshold minus 50 Wh and plus 50 Wh. All 32 trips were valid.

The sealed cases used rank-1 and rank-2 witnesses. Those ranks come from the two lowest thresholds, which the truncation did not change. None of the sealed cases had three time-reachable proxies, so the sealed SUMO panel did not depend on a third-site count. The trips were not rerun.

| Outcome | Count |
| --- | ---: |
| Predicted and observed feasibility agree | 24 |
| Predicted feasible, observed infeasible | 7 |
| Predicted infeasible, observed feasible | 1 |

All 32 simulated trips met the deadline. Every disagreement was a reserve disagreement. Rank 1 contributed 2 false-feasible trips and 1 false-infeasible trip. Rank 2 contributed 5 false-feasible trips. On the seven false-feasible trips, the observed minimum charge was 60.7 Wh to 166.9 Wh below the minimum implied by the predicted threshold plus 50 Wh. Simulated arrival was earlier than the predicted arrival on every trip; the median arrival difference was −63 s.

The model’s deadline predictions were conservative on this panel. The energy predictions were not uniformly conservative. A 50 Wh margin above the predicted threshold did not keep the reconstructed route above the reserve in every case. These trips test one reconstructed witness. Failure of that witness does not show that every route to the same proxy is infeasible. The runs are SUMO simulations of Casablanca geometry with simulated demand and battery trajectories. They are not field validation and they do not establish operational safety. No battery margin or model coefficient was tuned on these outcomes.

Historical Package 3, 56 trips, and Step 8, 36 probes, remain the earlier physical evidence. They used different seeds, horizons, and, for Package 3, the retained historical-motion predictor. Step 15B remains blocked because no sealed independent calibration corpus was added. Those historical results are not pooled with the 32 new trips.

## 6. Computational performance and external network generalization

The separately timed InTAS supplementary panel is useful historical evidence, but it is a 400-road footprint, four origins, two timing repeats, and 30 revisions. Its mixed trace also labels a rush-hour condition that the InTAS fit does not support. The historical InTAS configuration stores `reserve_wh = 5.0` with 10 ticks per Wh, so that reserve is 5 Wh, not 5% of capacity and not 1,340 Wh.

A new bounded campaign therefore used four extraction seeds, 800 roads, synthetic access proxies, free-flow travel, and scheduled restrictions. No Casablanca calibration was transferred. The new reserve was set explicitly to 1,340 Wh as a 5% policy on the 26,800 Wh capacity. The executed lifecycle uses the motion energy model with the InTAS vehicle parameters, including mass 1,500 kg. Query volumes were 4 and 16 origins, with 20 revisions covering single-road restrictions, multi-road restrictions, and reopenings, and three separately timed repeats. All 96 lifecycles completed. Exact outputs agreed across the four methods: 0 mismatches.

Median complete lifecycle time:

| Origins | Top-k repair | Complete rebuild | Maintained demand | Selective demand |
| --- | ---: | ---: | ---: | ---: |
| 4 | 296 ms | 507 ms | 1,031 ms | 421 ms |
| 16 | 426 ms | 948 ms | 1,976 ms | 936 ms |

On this panel, top-k repair was not slower than rebuild, maintained demand, or selective demand in any of the 24 block, volume, and repeat cells. That favorable timing result is limited to this small synthetic network, free-flow travel, and the stated restrictions. It is not a Casablanca calibration and not a field study. Maintained demand remained the slower baseline at both query volumes.

Experiment E compared top-k thresholds across methods. It did not claim a complete reachable-site count, so the truncation error does not change those lifecycle results.

The historical compact InTAS panel and the historical supplementary panel can be cited as earlier second-network timing evidence, with the 400-road footprint, shared or separately timed protocol as deposited, and the 5 Wh reserve disclosed.

## 7. What can be cited

Cite as current-model evidence:

- The corrected accessibility file and the new time-only comparison.
- The corrected Experiment A complete site sets, including the third-site thresholds at 900 s and 1,800 s.
- This campaign’s 1 s, 2 s, and 5 s current-model builds.
- This campaign’s vehicle, reserve, and forecast perturbations.
- The 32 sealed SUMO trips, with the route-level and simulation caveats above.
- The new 800-road InTAS lifecycles.

Do not cite the superseded Experiment A statement that a third site was energy-infeasible at capacity. That statement came from reading only two labels.

Cite only as historical, and not as current-model measurements:

- Supplementary Table 2 discretization and resource caps.
- Package 3 and Step 8 physical panels.
- The compact InTAS panel and the 400-road supplementary panel.
- Step 15B, which remains blocked.
- The superseded truncated Experiment A rows, and only as the record of the corrected error.

The reviewer-extension 540-job campaign was not repeated. Its computational findings remain the earlier query-volume and repair evidence.

## 8. Automated checks

`tests/test_timing_contract.py::test_release_active_lock_amendment_is_explicit_and_narrow` previously failed because it asked the current tree to satisfy a historical amendment. The amendment still approves only `online.py` and `release_study.py`, its parent lock hash is unchanged, and the sealed source hashes are still recoverable from repository history. The test now checks that historical contract. It does not require the later flagship sources to match the amendment, and it does not rewrite `configs/release.lock.json` or `configs/release_active_amendment_01.json`. After that change, the local full pytest suite passed. The same run again rewrote historical files under `results/v2/` and `docs/research_v2/`. Those files were restored from git.

`active_locked` itself remains strict for active compact reproduction. Current source drift against that amendment is still a live divergence, not a rewritten seal.

The historical manuscript checksums are a separate archive check. `dart-ev reproduce` and `scripts/verify_final_release.py` compare the live `paper/MANUSCRIPT.tex` and `paper/references.bib` with the earlier release manifest. Those live files were left unchanged. The later STEP 16 manuscript deposit is not replaced by the older sealed bytes.

## 9. Baselines, for the manuscript text

**Full-site index.** The same time-expanded graph is solved with a row for every reachable charging-site proxy, not only the best `k` sites. A query reads those rows. This is the complete per-site reference for accessibility counts. Reading only `k` labels from that index is not a complete site count.

**Maintained demand-driven evaluation.** The graph is updated after each revision, but no charge index is kept. Each query runs a backward search from the queried origins on the current graph. Answers are exact for that graph. Repeated queries recompute unless a cache is added.

**Selective demand-driven evaluation.** The graph is maintained, and previously computed origin answers are retained. After a revision, only answers whose supporting states changed are discarded and recomputed. Unaffected queries reuse the stored thresholds. The method is exact when the retained answer still matches a fresh search.

**Top-k repair and complete rebuild.** Top-k repair updates only labels that can change and stops propagation when a recomputed row is unchanged. Complete rebuild recomputes every label on the updated graph. Both return the same exact top-k thresholds when the implementation is correct.

## 10. Figures

- `figures/Fig1_energy_constrained_accessibility.pdf` and `.png`: exact staircases of energy-feasible accessibility against initial charge, with the time-only ceiling, the near-reserve band, and normal versus rush hour. These 300 s rank curves did not change, because rank-1 and rank-2 thresholds were unaffected by the truncation.
- `figures/Fig2_sensitivity_and_validation.pdf` and `.png`: ranks lost relative to the 1 s grid, vehicle and forecast threshold changes, and the 32 SUMO route checks. This figure was not regenerated from new Experiment B, C, or D measurements.
- `tables/complete_site_sets.csv`: complete time-only and energy-feasible site sets after the correction.

The earlier charge-accessibility figure was redrawn with staircases rather than interpolated curves. The mechanism illustration now shows the numerical toy charges and names the terminals as access proxies.

## 11. Limits

Mathematical exactness is exactness inside the finite prediction model. The 5 s grid can hide deadline-marginal sites that a 1 s grid still finds. Near the reserve, a few tens of watt-hours change the accessibility decision, and SUMO disagreed with the predicted reserve outcome on 8 of 32 reconstructed trips. At 300 s, energy constraints are often nonbinding once the charge is above about 1.8 kWh. At 900 s, a third proxy can be time-reachable and still require about 2.2 kWh to 2.6 kWh. At capacity, the corrected site sets on this panel agree with the time-only sets. None of these simulation results is an operational-safety claim.
