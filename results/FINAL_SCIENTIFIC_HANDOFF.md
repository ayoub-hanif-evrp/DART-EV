# Final scientific handoff

This note records the experimental analysis completed after the final scientific revision. The core algorithm, energy model, incremental repair mechanism and historical measurements were not changed. The manuscript text was not rewritten. Nothing was published on Zenodo.

Regenerate the analysis with:

```sh
python -m dart_ev.flagship.final_revision_analysis
python -m dart_ev.flagship.final_revision_catalog
```

## 1. Newly calculated results and denominators

| Result | Value | Denominator |
| --- | --- | --- |
| Ranking reversals | 41 | 430 complete pair-realizations |
| Reversals with predicted order Massira Corner then Afriquia Panoramique | 41 | 41 reversals |
| Rush-hour pairs with that predicted order | 6 | 21 rush-hour complete pairs |
| Persistent reversals, `min_t Δ_t > 0` | 4 | 6 focus pairs |
| Original direct +50 Wh joint success, normal / rush hour | 22/22 = 100.00% / 10/21 = 47.62% | original complete pairs |
| Additional-realization mean direct +50 Wh joint success, normal / rush hour | 52.73% / 64.76% | 10 realizations per condition |
| Rush minus normal difference | +12.03 percentage points | 10 vs 10 realizations |
| 95% unmatched bootstrap interval | −14.55 to +37.01 percentage points | 100,000 resamples, seed 20270102 |
| Matched-origin normal / rush / difference | 50.48% / 64.76% / +14.29 percentage points | 21 origins, 10 realizations |
| 95% matched bootstrap interval | −12.86 to +39.52 percentage points | 100,000 resamples, seed 20270102 |
| Direct versus estimated +50 Wh agreement | 429/430 | complete pair-realizations |
| Lost ranks / first / second | 31 / 15 / 16 | ranks finite at 1 s and lost at 5 s |
| Movement / grouped median penalties | 100.0186 s / 10.6497 s | 31 lost ranks |
| Reduction of unrounded medians | 89.35% | 31 lost ranks |
| Median paired penalty reduction and IQR | 90.0 s and 20.0 s | 31 lost ranks |
| Grouped deadline recovery | 31/31 | 31 lost ranks |

Protected earlier values remain unchanged: mixed-workload repair 18.462 s, reconstruction 20.154 s, paired ratio 1.065, high-change local ratio 6.239, label reduction 74.38%, working-set reduction 15.47%, correctness 432/432, median second-site gap 237.2 Wh.

The unmatched interval differs slightly from the approximate verification targets −14.42 and +37.03. The matched lower limit differs from −12.38. Both intervals were recomputed from the deposited proportions. The scientific conclusion is unchanged: both intervals include zero.

## 2. Systematic ranking reversals

For every complete pair and realization,

- `P = Q2 − Q1`
- `e1,t = E1,t − Q1`
- `e2,t = E2,t − Q2`
- `Δ_t = e1,t − e2,t − P`

The identity `Δ_t = E1,t − E2,t` holds on all 430 complete pair-realizations, with maximum absolute discrepancy 0. A reversal occurs exactly when `Δ_t > 0`. A reversal is persistent when `min_t Δ_t > 0`.

All 41 reversals are rush-hour pairs whose sealed forecast order is Massira Corner first and Afriquia Panoramique second.

| Origin | Gap (Wh) | Median e1 (Wh) | Median e2 (Wh) | Median e1−e2 (Wh) | Min / median / max Δ (Wh) | Reversals |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 1499520914 | 20.4 | 93.6 | −91.8 | 188.6 | 124.5 / 168.2 / 242.3 | 10/10 |
| 38503001 | 47.3 | 83.7 | −2.7 | 88.7 | 22.6 / 41.4 / 82.1 | 10/10 |
| 1499530971 | 64.7 | 84.9 | −52.2 | 137.6 | 64.5 / 72.9 / 118.2 | 10/10 |
| 579550540 | 67.2 | 72.1 | −84.6 | 165.8 | 76.3 / 98.6 / 161.5 | 10/10 |
| −511813252 | 237.2 | 98.5 | −71.1 | 170.4 | −82.7 / −66.8 / 41.2 | 1/10 |
| 1499542735 | 318.9 | 42.2 | −62.4 | 110.3 | −225.1 / −208.6 / −197.1 | 0/10 |

On these six pairs the first-ranked Massira route is underestimated in 9 or 10 of 10 realizations. The second-ranked Panoramique route is often overestimated. Direct +50 Wh outcomes on the four persistent pairs are mixed: both-pass counts are 3, 6, 6 and 8 of 10. The two larger-gap pairs pass on both routes in all 10 realizations.

The concentration is therefore associated with a repeated destination ordering, opposite signed energy errors, and, for the persistent cases, a model gap smaller than the typical error difference. The two remaining same-order pairs show that the destination ordering alone does not force a reversal when the gap is large.

## 3. Shared-route diagnostic findings

Ordered sealed routes confirm that all six first-ranked focus routes share 16 consecutive terminal segments ending at Massira Corner, and all six second-ranked focus routes share 12 consecutive terminal segments ending at Afriquia Panoramique. Within a pair, shared-edge counts are 1 to 10. The shared terminal sequences are therefore a cross-origin property of the destination approaches.

Three normal-traffic pairs have the same predicted destination order and 0 reversals in 30 pair-realizations. Five complete pairs with gap at most 100 Wh and a different destination order also have 0 reversals.

Screen-wave tripinfo and battery exports were available for 860 additional prescribed-route simulations and 91 original held-out screen simulations. Derived summaries retain duration, route length, waiting time, time loss, stopped samples, acceleration samples and braking samples. Across the focus pairs, median simulated arrival is earlier than the sealed forecast. Time-prediction error therefore does not by itself explain the energy-order reversal.

Unavailable or unused measurements: full local SUMO working directories contain additional edge, event and state files that are not required for the ranking identity. Common-charge +50 Wh timestep traces exist locally; the ranking diagnostic uses the screening required energies. No field trajectory or observed station energy was available.

These measurements support an association among destination order, shared terminal corridors, systematic signed energy error and small model gaps. They do not identify a causal mechanism.

## 4. Traffic-condition bootstrap comparison

The original held-out draw and the ten additional realizations are kept separate. The experimental unit for the new comparison is the traffic realization. Pair-realizations that share a realization are not treated as independent experiments.

Original direct +50 Wh joint success is 100.00% in normal traffic and 47.62% in rush hour. The ten additional realizations have mean success 52.73% and 64.76%. The mean difference is +12.03 percentage points. The 95% independent two-sample percentile bootstrap interval is −14.55 to +37.01 percentage points.

The original draw ranks normal traffic above rush hour. The additional realizations reverse that ordering on average. The bootstrap interval includes zero. The evidence does not support a consistent ordering of traffic-condition reliability.

## 5. Matched-origin sensitivity

Twenty-one origins have two finite alternatives under both conditions. Matching those origins, while still resampling realizations independently, gives mean success 50.48% in normal traffic and 64.76% in rush hour. The difference is +14.29 percentage points. The 95% interval is −12.86 to +39.52 percentage points. The matched analysis also does not support a consistent condition ordering.

Common-charge margins of 0, 25, 50, 100 and 150 Wh are reported in T18. Only the +50 Wh checks have a direct simulation. The other margins are analytical estimates from simulated screening requirements.

## 6. Movement-segmentation findings

The fixed-route diagnostic retains 31 lost ranks: 15 first ranks and 16 second ranks. The unrounded movement-level median penalty is 100.0185736 s. The unrounded grouped median penalty is 10.6496821 s. The reduction computed from those medians is 89.35%. The median paired reduction is 90.0 s, with interquartile range 20.0 s. Grouped rounding restores deadline feasibility on 31 of 31 frozen routes.

This remains a fixed-route diagnostic. It does not establish that rebuilding a grouped routing graph would recover every lost destination.

## 7. Recommended figures and tables

Main paper: F13, F16, T16 and T17. Supplement: F15, T18, ST08 and ST09.

F13 shows realization-level joint success as percentages on a 0–100% scale, with the original held-out realization as a dashed reference. F16 shows the six focus pairs against the reversal boundary and the distribution of reversal margins. F15 pairs movement-level and grouped penalties on the 31 lost ranks.

## 8. Limitations and unsupported interpretations

- Do not treat the 430 pair-realizations as 430 independent experiments.
- Do not pool the original held-out draw with the ten later realizations.
- Do not claim that rush hour is uniformly more or less reliable than normal traffic.
- Do not claim that shared terminal corridors cause the ranking reversals.
- Do not treat analytical margins other than the direct +50 Wh checks as simulated outcomes.
- Do not treat the rounding diagnostic as evidence that a rebuilt grouped graph would recover every lost destination.
- A failed prescribed route does not prove that no other path is feasible.
- Sites beyond the three curated access proxies remain hypothetical.
- No new city, algorithm or machine-learning method was introduced.

## 9. Zenodo package

The complete local publication package is `EV-Charging-Accessibility-Dataset-V3/`. The upload archive is `EV-Charging-Accessibility-Dataset-V3.zip`. The historical V1 release and the later complete dataset folder were left unchanged. No new DOI is assigned here.

The previous research dataset DOI stated for this revision is `10.5281/zenodo.25871573`. Public lookup of that identifier was not independently confirmed in this session. The repository provenance continues to cite Casablanca-SUMO v2.2 as `10.5281/zenodo.21794792`.

The ZIP was validated by reading every archive member and matching the SHA-256 manifest. Exact ZIP size and checksum are recorded after the final archive write in the completion report and in `EV-Charging-Accessibility-Dataset-V3/VALIDATION.md`.
