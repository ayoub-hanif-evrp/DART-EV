# Stage 8 final scientific decision

**SUPPORTED_SELECTIVE_POLICY**

The development gate was **GO** for `entry-point` against `CT-distance`. The operating point uses H+C-entry time, E-entry energy, no learned correction and 0 Wh added margin. Development paired effects were -3.12 pp safe access and +3.12 pp reserve breaches avoided. The original point policy qualified as a fallback. All registered positive-margin or residual-corrected historical CRM operating points missed the joint development gate.

The signed equal-draw corrections estimated from 12 training draws were +3.56 Wh for historical peak energy and +399.26 Wh for distance. The two previously held-out origins use the global value for adaptive policies.

## Fresh U2 comparison

On the fixed 8%, 10%, 12% SOC band, the conservative paired safe-access difference was **-2.78 pp** with two-sided 95% t interval [-5.16, -0.40] and one-sided lower limit -4.72 pp. The paired reserve breach reduction was **+7.41 pp** with t interval [+5.11, +9.71] and one-sided lower limit +5.53 pp. The identification intervals were [-2.78, -2.78] pp and [+7.41, +7.41] pp, respectively.

Across 216 requests per policy and 12 independent draws, CT-distance produced 150 verified safe arrivals, 18 breaches and 48 abstentions. entry-point produced 144 verified safe arrivals, 2 breaches and 70 abstentions. Unknown safe status affected 0 and 0 requests, respectively. The upper mean capped losses were 860.25 and 880.66 s.

The bootstrap envelope for avoided reserve breaches per chosen route was [+6.90, +11.81] pp. The known selected denominators were 168 for CT-distance and 146 for entry-point.

### Strong comparator checks

Effects refer to the same fresh primary menus.

- **HT-distance**. Safe access -2.78 pp [-5.16, -0.40] and breaches avoided +7.41 pp [+5.11, +9.71]. First-route choice or abstention differed in 10.19% of menus.
- **historical-point**. Safe access +0.46 pp [-0.56, +1.48] and breaches avoided -0.46 pp [-1.48, +0.56]. First-route choice or abstention differed in 0.93% of menus.
- **distance-global-0**. Safe access +6.02 pp [+5.00, +7.04] and breaches avoided -0.46 pp [-1.48, +0.56]. First-route choice or abstention differed in 6.48% of menus.
- **distance-margin-0**. Safe access -2.78 pp [-5.16, -0.40] and breaches avoided +7.41 pp [+5.11, +9.71]. First-route choice or abstention differed in 10.19% of menus.

Every fresh primary criterion passed.

Run coverage was 99.65% and complete-menu coverage was 98.61%. 288 probe assignments and 24 no-probe controls used six workers. The archived run ledger preserves all statuses and bounded technical attempts. Forecast issue to final probe completion took about 27.0 minutes.

Comparisons with HT-distance, historical point, the separately calibrated distance family and the historical CRM families use those same requests and locked operating points. Paired intervals and subgroup sensitivities are available for each. The inference covers new synthetic demand draws within the same U2 geometry and fixed route menu.
[Primary table](../../results/stage8/tables/T04_locked_policy_outcomes.md) · [Robustness and ablations](../../results/stage8/tables/T05_robustness_and_ablations.md)

Safe-access support was specific to the registered 5 pp tolerance. The 2.5 pp and zero-loss sensitivity margins did not pass.

Using H-TD to rank routes with the selected policy's same energy predictions and feasibility rule gave identical first choices and abstentions. The result supplies no evidence of an entry-time ranking advantage on these menus.

The supported operating point is the original zero-margin point policy. The paired historical energy and corrected distance benchmarks above delimit the claim. The result establishes the registered safety/access trade-off against distance-only routing at D's operating point.

## Exposed Stage 7 physical diagnostic

Across 475 valid matched R/U2 route–draw pairs, 22 distinct pairs changed reserve feasibility at a primary SOC value. 5 were on corridor paths spanning 4 draws and 2 origins. Indirect changes are descriptive. The analytical U2-minus-R area bounds over the 6–15% SOC interval were [-0.754, +0.550] pp for one site and [-0.182, +0.396] pp for two sites. These intervals describe outcome identification. Sampling intervals are reported separately.

Stage 7 outcomes had already motivated method development. They support retrospective diagnostics only. The fixed synthetic network, two demand templates, one request time, 5% reserve and three site proxies define the estimand. Calibration and physical verification are conditional on the simulator.

[Continuous SOC results](../../results/stage8/tables/T02_critical_soc.md) · [Figure index](FIGURE_INDEX.md) · [Independent audit](AUDIT.md)
