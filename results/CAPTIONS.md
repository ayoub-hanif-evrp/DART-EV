# Figure captions

## Figure F01

Study area in central Casablanca. Analysed roads are drawn in WGS 84 / UTM zone 29N. Squares mark the three curated charging stations. Open circles mark hypothetical sites in the 100-site inventory. Triangles mark trip origins A–H. Magenta segments are the disrupted roads R1–R4. Panel (b) enlarges the corridor beside S1.

## Figure F02

Finite first and second ranks at a 300 s deadline. (a) Eight primary origins, 16 origin-condition cases. (b) Twenty-four new origins, 48 cases. Counts fall as the planning step coarsens from 1 s to 5 s. The dotted line is the number of cases.

## Figure F03

Common-energy success on 43 complete pairs. Both prescribed routes receive the second-site threshold plus the added charge. A pair succeeds only if both routes keep the 1,340 Wh reserve and arrive within 600 s. At +50 Wh, 22/22 normal pairs and 10/21 rush-hour pairs succeed.

## Figure F04

Matched lifecycle ratios on the three-site inventory. Points are the four timing blocks; lines join median ratios. The clock includes initialisation, 30 revisions and the intervening queries. (a) Four queried origins. (b) Eight queried origins. A ratio above 1 means repair is faster. At 5 s and eight queries, rebuild is faster on one block.

## Figure F05

Median repair lifecycle at eight queried origins. Each bar is the median of four block medians. Cost rises sharply at finer steps. The 25-site inventory is a scale check with 22 hypothetical sites.

## Figure F06

Demand comparators on a constant 32-origin graph at a 5 s step. Points are blocks; lines join medians. Repair is slower than maintained demand at one queried origin and faster from eight queried origins onward. The 2.059 median is the 32-query maintained-demand ratio only.

## Figure F07

Index efficiency. (a) Retained-label reduction of top-k repair relative to full repair on the inventory panel. At 100 sites the reduction is 74.38%. (b) Current working-set reduction after index construction. At 100 sites and seed 2026120401 the reduction is 15.47%. The shaded region marks inventories that include hypothetical sites.

## Figure F08

Signed simulator-minus-model error on 91 sealed routes at a 600 s deadline. Horizontal marks are medians. Positive error means the simulator required more entry charge than the model threshold.

## Figure F09

Ranks that are finite at 1 s and lost at 5 s. Every lost rank has positive padding after the 1 s witness is replayed with 5 s advancement. Second-rank losses are 16 of 21.

## Figure F10

Forecast lookups at a 600 s deadline. A route is multi-bin when its movement lookups occupy more than one 300 s bin. Of 91 routes, 63 are multi-bin and 36 have at least one cost-changing switch.

## Supplementary Figure S01

Matched lifecycle ratios on the 25-site inventory, drawn as in Figure 4. Repair is faster than every comparator in every block. The closest cells are 5 s and four queries.

## Supplementary Figure S02

Three-site block ratios at eight queried origins. (a) Index rebuild. (b) Maintained demand. (c) Selective demand. Marker and line style distinguish the 1 s, 2 s and 5 s steps. At 5 s, index rebuild is faster than repair on block B02.

## Supplementary Figure S03

Mixed 20-revision lifecycle time against inventory size, eight validation blocks. The shaded region marks hypothetical site counts.

## Supplementary Figure S04

Rebuild divided by repair on 100-revision workloads with three curated sites. The high-change local workload has median ratio 6.239. The mixed workload is near parity.

## Supplementary Figure S05

Placement-seed sensitivity of full rebuild divided by top-k repair on block B00.

## Supplementary Figure S06

Positions with at least k finite ranks under normal traffic, 300 s deadline, primary seed. Positions share origins and are not independent trials.

## Supplementary Figure S07

Direct +50 Wh pair classes. Normal traffic: 22 both-pass. Rush hour: 10 both-pass, 8 only-first, 3 only-second.

## Supplementary Figure S08

Equal-origin first-rank decisions at 1,742 Wh on the eight primary origins. Normal traffic remains 8/8 at every step. Rush hour is 6/8 at 1 s and 2 s, and 5/8 at 5 s.
