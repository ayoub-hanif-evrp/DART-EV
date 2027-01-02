# Captions

## Figure F01

Study area in central Casablanca. Analysed roads are drawn in WGS 84 / UTM zone 29N. Squares mark the three curated charging stations. Filled triangles mark the eight primary origins A–H. Open inverted triangles mark the 24 additional origins. Magenta segments are the disrupted roads R1–R4. Panel (b) enlarges the corridor beside S1.

## Figure F02

Illustrative identity change. At the successor, labels (A, 5) and (B, 7) become (C, 5) and (B, 7). The parent is terminal for A at reserve 2 and is joined to the successor by a zero-energy connection. Its two ranks change from (2, 7) to (2, 5). The drawing is an example, not a measured Casablanca path.

## Figure F03

Inventory size and index cost. (a) Median retained labels for the complete index and the bounded top-k index. Points are validation blocks. (b) Reconstruction speedup, defined as all-site rebuild cold time divided by top-k rebuild cold time. The shaded region marks inventories that include hypothetical sites.

## Figure F04

When index maintenance pays off on a constant 32-origin graph. (a) Maintained demand divided by repair. (b) Selective demand divided by repair. Points are the four blocks; lines join medians. Repair is slower in median at one and two queried origins and faster from eight queried origins onward. At two queried origins, repair wins one of four blocks against each demand baseline. The 2.059 median is the maintained-demand ratio at 32 queried origins only.

## Figure F05

Local and broad revisions on the three-site panel at 1 s and eight queried origins. (a) Fraction of states recomputed by top-k repair. (b) Update time on a logarithmic scale. Marks are individual updates; horizontal strokes are medians. Graph no-ops, local changes and broad changes are separated. The 100-revision workloads are reported separately.

## Figure F06

Matched lifecycle ratios on the three-site inventory. Points are the four timing blocks; lines join median ratios. The clock includes initialisation, 30 revisions and the intervening queries. (a) Four queried origins. (b) Eight queried origins. A ratio above 1 means repair is faster. The 25-site companion is Figure S08.

## Figure F07

Access as a function of departure energy on the eight primary origins, 300 s deadline and 1 s reference grid. Each origin has equal weight. (a) Normal traffic. (b) Rush hour. Solid curves are one distinct site; dashed curves are two distinct sites. The dotted guide is 1,742 Wh.

## Figure F08

Finite first and second ranks at a 300 s deadline. (a, b) Eight primary origins. (c, d) Twenty-four additional origins. Normal and rush-hour conditions are separated. The dotted line is the panel denominator. Counts are discrete feasibility decisions, not interpolated curves.

## Figure F09

Energy prediction errors on prescribed routes at 600 s. (a) Signed simulator-minus-model error on 91 sealed routes, with medians. (b) Estimated routes missing the reserve as the added charge increases, and the directly observed count at +50 Wh. Positive error means the simulator required more entry charge than the model threshold.

## Figure F10

Two alternatives at a common charge on 43 complete pairs. (a) Estimated pairs in which both routes pass, by added charge above the second-site threshold. Open circles mark the directly checked +50 Wh outcomes. (b) Direct classifications at that common charge. Five missing second routes lie outside the 43-pair denominator.

## Supplementary figure S01

Retained-label reduction of top-k repair relative to the complete index for k = 1, 2, 3, 5 and 10, on inventories of 25, 50 and 100 sites. Sites above the three curated proxies are hypothetical.

## Supplementary figure S02

Current process working-set reduction across three placement seeds. Isolated peak measurements are not shown. Working-set reduction is not the label-count reduction.

## Supplementary figure S03

Three-site repair cost at eight queried origins. (a) Lifecycle time. (b) Isolated peak working set. Points are block medians. Site inventory and queried origin count are fixed.

## Supplementary figure S04

First-, second- and third-site availability on the 1, 2 and 5 s grids at a 300 s deadline. (a) Eight primary origins. (b) Twenty-four additional origins. Missing ranks remain in the denominator. No third rank is finite on this three-site panel.

## Supplementary figure S05

Deadline slack and movement count for ranks that are finite at 1 s and lost at 5 s. The sample contains lost ranks only. Second-rank losses are 16 of 21.

## Supplementary figure S06

Forecast-bin use and cost-changing switches. (a) 300 s audits. (b) 600 s routes. Labels use P for the eight primary origins, A for the additional origins, N for normal traffic, R for rush hour, and 1 or 2 for the rank. A new lookup in a later bin is distinct from a route that merely ends after a boundary. At 300 s no audited route uses more than one bin.

## Supplementary figure S07

Simulated route requirements for 43 complete pairs. The dashed line is equal simulated requirement. Open circles mark the four pairs whose simulated energy order reverses even though the model still ranks the first site below the second.

## Supplementary figure S08

Matched lifecycle ratios on the 25-site inventory, drawn as in Figure F06. The 22 added sites are hypothetical. Every plotted block ratio is above 1; the smallest is 1.007 at 5 s and four queries.

## Supplementary figure S09

Three-site block ratios at eight queried origins. (a) Index rebuild. (b) Maintained demand. (c) Selective demand. Marker and line style distinguish the 1, 2 and 5 s steps.

## Supplementary figure S10

Rebuild divided by repair on 100-revision workloads with three curated sites. The high-change local workload has median ratio 6.239. The mixed workload is near parity.

## Table T01

Network, origin panels, site inventories, time grids, deadlines and vehicle parameters.

The primary inventory uses three curated street-access proxies. Inventories above three sites add hypothetical geometry-only placements. Demand, traffic and battery outcomes are simulated.

## Table T02

Exact comparison methods, retained information, update behaviour and timing protocol.

The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, 30 revisions and later queries. Ratios use the median within each block, then the median of the four block ratios.

## Table T03

Inventory scaling, retained labels, reconstruction and repair performance.

Values are medians across eight validation blocks at placement seed 2026120401. Reconstruction speedup is all-site rebuild cold time divided by top-k rebuild cold time. Inventories above three sites include hypothetical placements.

## Table T04

Fixed-extent comparison on a constant 32-origin graph, including sparse-demand losses.

At one queried origin, maintained demand is faster than repair in every block. At two queried origins, repair is slower in median but wins one of four blocks against each demand baseline. The 2.059 median applies only to 32 queried origins.

## Table T05

Matched 100-revision workloads: effective changes, cumulative changed arcs, recomputed states, times and paired ratios.

The 6.239 rebuild / repair ratio belongs only to the high-change local workload. The mixed workload is near parity. This 100-revision comparison is separate from the 30-revision timing panels.

## Table T06

Three-site time-resolution comparison with absolute lifecycle times, paired ratios and block wins.

Each ratio is comparator time divided by top-k repair time. A ratio above 1 means repair is faster. The 25-site companion is Table ST04. One 5 s, eight-query rebuild block on the three-site panel is below 1.

## Table T07

Finite first- and second-site availability at a 300 s deadline by panel, traffic condition and grid.

The combined 64 origin-condition cases give finite first ranks 63, 61 and 48, and finite second ranks 21, 13 and 5, at 1, 2 and 5 s. Missing ranks remain in the denominator.

## Table T08

Route error by traffic condition and rank, with reserve failures at the model threshold plus 50 Wh.

Signed error is simulator requirement minus model threshold. At +50 Wh, 14 of 91 sealed routes miss the 1,340 Wh reserve: 0 of 46 normal routes and 14 of 45 rush-hour routes. Five cases had no witness and are outside the 91-route denominator.

## Table T09

Common-charge results at 600 s. Direct classifications are separated from estimated margins.

Forty-three pairs have both prescribed routes. Five missing second routes lie outside that denominator. At the directly checked common charge equal to the second-site threshold plus 50 Wh, 32 pairs keep both routes, 8 keep only the first, 3 keep only the second, and 0 keep neither. Estimated both-pass counts at 0, 25, 50, 100 and 150 Wh are 23, 25, 32, 41 and 43. Only +50 Wh was checked by direct simulation at the common charge.

## Table ST01

Three-site block ratios.

Each value is the comparator median lifecycle divided by the repair median lifecycle in that block.

## Table ST02

Independent checks retained for the manuscript.

Bounded two-site labels were compared with complete-site witnesses on 48 origin-condition cases. Timing panels required matching phase digests. Independent forward certificates cover a sample of the three-site panel only.

## Table ST03

Forecast-bin counts and ranks lost between the 1 s and 5 s grids.

At 300 s, 0 of 53 audited routes use more than one bin. At 600 s, 63 of 91 routes do, including two final lookups that start in the next bin. Of those 63, 36 change a movement cost. Sixteen of 21 finite 1 s second ranks are lost at 5 s. The lost-rank sample contains only ranks that disappear.

## Table ST04

Matched lifecycle ratios on the 25-site inventory.

The 22 added sites are hypothetical. This panel is a scale check. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.

## Table ST05

Current working set after index construction.

Values are medians of three repeats. Working-set reduction is not peak resident memory and is not the label-count reduction. At 100 sites and seed 2026120401 the working-set reduction is 15.47%, while the inventory-panel label reduction is 74.38%.

## Table ST06

Thirty-revision update classes on the three-site panel at 1 s and eight queried origins.

Graph no-ops, local revisions and broad revisions are reported separately. The 100-revision workloads are in Table T05.

## Figure F11

Distribution of additional model energy required for a second distinct charging site on the original 600 s panel. Points are complete origin-condition pairs. Panel (a) is normal traffic. Panel (b) is rush hour.

## Figure F12

Model energy gap against the difference of simulated first-minus-second prediction errors. The dashed line is the ranking-reversal boundary. Panel (a) is the original held-out realization. Open rings mark reversals. Panel (b) shows the ten later independent realizations; those routes share a realization and are not independent experimental units.

## Figure F13

Direct common-charge joint success at the second-site threshold plus 50 Wh. Panel (a) is normal traffic. Panel (b) is rush hour. Points are the ten additional realizations. The dashed line is the original held-out realization.

## Figure F14

Accessibility as a function of departure energy and planning resolution on 64 origin-condition cases at a 300 s deadline. Panels (a) and (c) use a linear energy axis over 1,742–2,000 Wh. Panels (b) and (d) show the full-battery reference at 26,800 Wh separately.

## Figure F15

Fixed-route rounding diagnostic. Panel (a) shows accumulated movement-level penalties on retained witnesses. Panel (b) pairs movement-level and grouped penalties on ranks that are finite at 1 s and lost at 5 s. Energy samples and destinations are frozen.

## Table T10

Additional departure energy required for a second distinct charging site.

Gaps are model thresholds Q2 − Q1. Original 600 s values are a reanalysis of deposited pairs. The later traffic realizations reuse the sealed forecast thresholds, so the second-site gap distribution is unchanged and is not independent evidence. Quartiles use the inclusive method.

## Table T11

Available-case second-site energy gaps at 300 s by planning step.

Missing second ranks remain in the observation denominator and are excluded from the gap distribution.

## Table T12

Predicted joint feasibility of 43 complete pairs from archived simulated requirements.

The minimum additional margin has median 0.0 Wh. Direct +50 Wh classifications agreed with the predicted class on 43 of 43 pairs. Deadline failures on the direct +50 Wh checks: 0.

## Table T13

Combined accessibility of 64 origin-condition cases at selected departure energies.

Deadline exclusions count curated sites unreachable within 300 s. Energy exclusions count time-reachable sites whose threshold exceeds the departure energy.

## Table ST07

Fixed-route rounding penalties on retained witnesses.

On 31 ranks lost from 1 s to 5 s, grouped rounding restored deadline feasibility on 31 fixed 1 s routes. Graph-level aggregation was not applied.

## Table T14

Independent correctness validation of the matched temporal-resolution benchmark.

Each configuration reconstructs the current graph and certifies thresholds by raw-sample forward propagation. Validation was outside the performance clock.

## Table T15

Realization-level held-out simulation summaries.

10 realizations were completed. Routes that share a realization are not treated as independent replications. Estimated requirements and direct +50 Wh outcomes are stored separately.

## Figure F16

Systematic ranking reversals on rush-hour pairs whose predicted order is Massira Corner then Afriquia Panoramique. Panel (a) plots model energy gap against the signed error difference; the dashed line is the reversal boundary. Faint points are individual realizations and filled points are pair medians. Panel (b) shows reversal margins ordered by increasing model gap. The dashed line is zero.

## Table T16

Ranking-reversal diagnostics for the six rush-hour pairs with predicted order Massira Corner then Afriquia Panoramique.

Signed errors are simulated required energy minus the sealed model threshold. A reversal occurs when Δt = E1,t − E2,t > 0. All 41 reversals among 430 complete pair-realizations belong to these pairs. Values are computed from unrounded observations and rounded here for presentation.

## Table T17

Direct common-charge joint success at Q2 + 50 Wh by traffic condition.

The original held-out draw is kept separate. Realization-level differences use an independent two-sample percentile bootstrap with 100000 resamples and seed 20270102. The 430 pair-realizations are not treated as independent experiments. Both bootstrap intervals include zero.

## Table T18

Realization-level common-charge joint success at added margins of 0, 25, 50, 100 and 150 Wh.

Margins other than the direct +50 Wh checks are analytical estimates from simulated screening requirements. Direct and estimated +50 Wh outcomes are reported separately.

## Table ST08

Sealed-route characteristics for the six rush-hour pairs with the investigated destination ordering.

All six first-ranked routes share 16 consecutive terminal road segments ending at Massira Corner. All six second-ranked routes share 12 consecutive terminal segments ending at Afriquia Panoramique. Within-pair shared-edge counts are smaller. Trajectory summaries use screen-wave tripinfo and battery exports. Shared corridors do not by themselves identify a causal mechanism.

## Table ST09

Paired fixed-route rounding penalties on ranks lost from 1 s to 5 s.

Fixed-route diagnostic. Grouped rounding on frozen routes does not establish that rebuilding a grouped routing graph would recover every lost destination. The percentage reduction uses the unrounded medians.

