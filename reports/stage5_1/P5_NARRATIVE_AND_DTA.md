# DTA 2027 positioning for independent review

## Official submission check

Checked on 29 November 2026 in the project time zone. The current organizer submission page and key-dates page both list **31 January 2027** for short papers, with notification on **1 March 2027**. The 11th International Symposium on Dynamic Traffic Assignment will take place **9–11 June 2027** at Université Gustave Eiffel in Champs-sur-Marne, France. The organizer pages have yet to publish paper length, the formatting template, review criteria or a submission link. The scientific scope includes traffic simulation, route choice and time-dependent networks. [Official submissions](https://dta2027.org/submissions/) · [Official key dates](https://dta2027.org/key-dates/) · [Official scientific scope](https://dta2027.org/about/)

## Literature and contribution boundary

| Source | Relationship to the evidence |
|---|---|
| Chabini (1998), discrete dynamic shortest paths | Link entry time matters in a time-dependent route problem. The audited estimators use departure snapshots and the realized clocks show when the vehicle actually encountered the affected links. [Publisher](https://doi.org/10.3141/1645-21) |
| Kaufman, Smith and Wunderlich (1998), fixed points in dynamic traffic assignment | Traffic dynamics and route choices interact in predictive assignment. Each audited route begins at a common observed state and then follows its own simulated traffic trajectory. The separate route experiments do not estimate an equilibrium. [Publisher](https://doi.org/10.1016/S0968-090X(98)00005-9) |
| Elmachtoub and Grigas (2022), Smart Predict then Optimize | Their decision-loss framework motivates checking the downstream choice alongside forecast accuracy. This study evaluates fixed estimators and their regret within the bounded charging-access menu. [Publisher](https://doi.org/10.1287/mnsc.2020.3922) |
| Baum et al. (2019), shortest feasible paths with charging stops | Energy feasibility is a route constraint. This panel has a simpler distance-based surrogate and site proxies and does not model charging stops or their services. [Publisher](https://doi.org/10.1287/trsc.2018.0889) |
| Graf, Harks and Palkar (2022), dynamic traffic assignment for EVs | Their energy-feasible dynamic equilibrium formulation is distinct from the matched microscopic route evaluation here. [Publisher](https://doi.org/10.4230/OASIcs.ATMOS.2022.6) |
| SUMO lane/edge and vehicle-route output definitions | The two measurement primitives use different sufficient statistics, support and pooling. Independent reconstruction reads the vehicle seconds, speed fields and verified exit clocks. [Edge measures](https://sumo.dlr.de/docs/Simulation/Output/Lane-_or_Edge-based_Traffic_Measures.html) · [Vehicle routes](https://sumo.dlr.de/docs/Simulation/Output/VehRoutes.html) |

## Provisional title and narrative

**Beyond Travel-Time Prediction Accuracy: The Decision Value of Traffic Information for Redundant EV Charging Access**

Lead with the single confirmatory two-site regret interaction and its magnitude relative to the 30 s interpretation scale. Show same-route error and decision regret side by side. Compare each current primitive against its historical counterpart and use the competitive H-T baseline to qualify all generalizations. Then show the equal-mean, higher-variability long-approach result and its sign reversals. Give the low-SOC feasibility counts by unique origin first, followed by the repeated origin-draw counts. Keep the two added contrasts as explicitly post-confirmatory exploratory results.

The design holds the route menu, one decision time, observed cutoff state, five origins and three charging-site proxies fixed. Randomization is through 20 independent synthetic demand and behavior draws. The current fields pool one matched cutoff record. Historical fields pool supported observations across four recurring training runs. Both use the same primitive-specific support rules, a common free-flow fallback and the same connector allowance. The strategy contrast combines differences in observation age, contemporaneous traffic state, sampling support and pooling. The origins and approaches have fixed spatial and geometry differences. Do not use the results to identify a causal effect of age, exposure assignment or redundancy itself.

The two selected routes are separate realized counterfactuals. Their set loss is the worse of the two restricted request times. This is a bounded choice-performance measure. It gives no station service, charging queue, availability, outage-probability or joint reliability estimate. The modeled SOC threshold comes from a distance-based engineering surrogate rather than measured energy. Field and operational claims require separate evidence.

This document records evidence positioning for the independent review. The final short paper and any submission remain in P6.
