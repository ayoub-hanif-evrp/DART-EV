# Stage 7 scientific decision

**SUPPORTED_MECHANISM_ONLY**

The validation-locked comparator was **CT-distance**. The primary SOC band was 8%, 10%, 12%. The U2 comparison included 20 independent synthetic demand and behavior draws. Positive baseline-minus-proposed effects favor the proposed policy.

The paired loss effect was **-307.31 s** with a 95% paired t interval of **[-349.96, -264.67] s** and a whole-draw bootstrap interval of **[-344.74, -266.14] s**. The outcome identification bounds were **[-307.31, -307.31] s**. The loss interpretation scale was 30 s.

Across draws, the effect SD was 91.12 s and the median was -313.83 s. There were 0 favorable draws, 0 ties and 20 unfavorable draws.

The comparator's all-request capped loss fell within [880.02, 880.02] s, and proposed loss within [1187.34, 1187.34] s. Verified safe arrival shares were 67.22% and 44.44%, respectively. Abstention shares were 22.22% and 55.56%. The all-request reserve breach contrast bounds were [10.56, 10.56] pp. The policies chose different routes or abstention in 144 of 360 matched primary menus. [Primary table](../../results/stage7/tables/T05_primary_decision.md)

The evaluation ledger has 960 planned replays, with 3 censored, 3 invalid, 954 valid. Valid or verified-censored coverage was 99.69%. Complete oracle coverage was 99.17% in R, 98.33% in U2.

At the causal cutoff the U2 corridor's median paired relative speed change was -51.82%. A decline of at least 20% occurred in 20 of 20 draws with observed speed in both arms. [Paired cutoff observations](../../results/stage7/figure_data/matched_eval_corridor.csv)

Of 475 valid R/U2 route pairs, 22 shifted peak demand by at least 2 Wh and changed reserve feasibility in the primary band. Five exposed route–draw pairs accounted for such changes across four draws and two origins. Their U2-minus-R peak differences ranged from −95.84 to +84.44 Wh. The remaining 17 changes were on routes without direct corridor links. [Matched physical data](../../results/stage7/figure_data/matched_energy_and_time.csv)

The separate implementation rebuilt 25,200 decisions, 20,160 calibration rows and the draw-level uncertainty. It checked 128 raw route witnesses. A clean checkout regenerated 39 numerical table and source files, checked 30 plot-linked files and executed six deterministic SUMO cases. The local archive verified 18,494 member SHA-256 digests. [Reproduction evidence](REPRODUCIBILITY.md)

### Why the primary comparison failed

On the 360 U2 primary menus, CT-distance served 242 requests safely, recorded 38 reserve breaches and abstained 80 times. Proposed served 160 requests safely and abstained 200 times, with zero observed reserve breaches. The proposed, fixed-fusion and historical policies with the 10% guard made identical one- and two-site choices on all 360 menus. Dropping the hard guard reduced capped loss to 858.50 s and raised observed reserve breaches to 31.67%. These comparisons locate the main trade-off in route acceptance under the tested guard and loss. [Primary table](../../results/stage7/tables/T05_primary_decision.md) · [Ablations](../../results/stage7/tables/T06_ablations.md)

On valid U2 route records, entry fusion reduced motion-time MAE from 118.18 s for CT to 81.35 s. Historical time-dependent MAE was 80.97 s. Peak-energy MAE was 151.27 Wh for the dynamic fit, 151.50 Wh for the historical fit and 397.91 Wh for distance-only. Nominal connector-inclusive route lengths agreed with actual tripinfo lengths within 30.33 m, with a median difference of −13.97 m. The forecast improvements against CT and distance-only translated into higher primary loss under the registered guard. [Forecast benchmark](../../results/stage7/tables/T04_forecast_benchmark.md)

At 30% SOC the descriptive CT-minus-proposed contrast was +13.58 s with a paired interval of [8.48, 18.69] s. Under the primary SOC band, the spatially held-out origins showed −219.68 s [−269.54, −169.83]. The absolute effect in R was −332.24 s. In U2, known two-site safe access was 38.06% with CT-distance and 21.39% with the proposed policy. These secondary results condition on the same small set of origins, and their intervals are unadjusted. [Robustness](../../results/stage7/tables/T07_robustness.md) · [Two-site evidence](../../results/stage7/tables/T08_two_site.md)

The realized primary t interval half-width was 42.65 s. It exceeded the 20 s planning target and still placed the whole interval well beyond the 30 s interpretation scale in the adverse direction. The three invalid probe outcomes were retained. They do not widen this primary contrast because its selected loss differences remained identified. The calibration percentages are empirical and based on synthetic outcomes. Residual fits use completed training traces, while verified censors contribute to the all-case loss.

The inference conditions on the synthetic demand generator, fixed network, candidate menus, one request time, U2 geometry and the representative EV model. Different choices may produce different post-decision traffic. The observed physical changes cannot by themselves isolate speed, auxiliary load, queues, junctions, vehicle interactions, randomness or teleport effects. The parking/street endpoints represent access to site proxies. Field calibration, charging service and population-level reliability remain outside the evidence.

[Results index](RESULTS_INDEX.md) · [Figures and sources](FIGURE_INDEX.md) · [Ablations](../../results/stage7/tables/T06_ablations.md) · [Robustness](../../results/stage7/tables/T07_robustness.md)
