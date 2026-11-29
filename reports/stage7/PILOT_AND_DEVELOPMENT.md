# Stage 7 pilot and development ledger

The first gate was the 60% reference battery trajectory with direct SOC checks around its estimated reserve boundary. The toy fixture covers auxiliary load, steady speed, braking, internal junctions, known censoring and a short arrival. Real reference and paired low-SOC cases use the same demand, seed, route and predecision physical state. [Physical audit](PHYSICAL_ENERGY_AUDIT.md)

The initial network attempts exposed output-only tripinfo and vehroute device declarations and formatting differences in the stored state. The correction compares normalized dynamics, preserves observed state fields and verifies event prefixes separately. The screen narrowed to a geometry-only 24-route panel before supervised cohorts. The earliest screen and instrumentation attempts remain available as local raw evidence.

Two independent engineering draws passed the prespecified U1 and U2 corridor manipulation checks. The recorded measures include weighted speed, completed link passage time and count, waiting, activation/return speeds and lane permissions. Variation in queues and waiting is retained. U1 supplied development labels. U2 participated in engineering only and was reserved as a family from supervised fit, calibration and model selection. [Compact manipulation evidence](../../results/stage7/manipulation.json)

Eight additional direct SUMO executions varied auxiliary load or recuperation on the same R and U2 reference route within each arm. The ±400 W change moved peak demand by about ±57.44 Wh in R and ±61.67 Wh in U2. Reducing recuperation to 45% increased peak demand by 255.68 and 209.84 Wh, respectively. Increasing it to 80% decreased peak demand by 191.76 and 157.38 Wh. All eight reproduced the corresponding reference motion time. These checks measure model sensitivity at two fixed paths, with distinct paths across arms. [Numerical rows](../../results/stage7/parameter_sensitivity.json)

The 12-draw R/U1 training labels supply historical models, energy fits, nested leave-one-draw-out residuals and the policy-independent SOC screen. The training ledger retains 381 valid replays and three invalid probe teleports. An independent read verified the first and last valid boundary runs and all three invalid event witnesses against their matched pre-decision states.

The initial grid selected 8%, 10% and 12% SOC. Mixed feasibility occurred in 107 of 288 menus (37.15%), and at least one safe alternative was known in 189 of 288 (65.63%). All four development origins contributed mixed cases. The initial grid therefore passed without refinement. [Training ledger](../../results/stage7/training.json) · [Registered ranking output](../../results/stage7/soc_screen.json)

The independent 8-draw R/U1 validation set supplies hyperparameter and credible baseline selection. Alternate development weights, losses and selected input hashes belong to the development records. The holdout family and both held-out origins are excluded from supervised development. The fitted model requirement is physical and methodological qualification, regardless of which policy leads on validation.

The local tracker records the active gate and actual outcomes available. [Progress](PROGRESS.md)
