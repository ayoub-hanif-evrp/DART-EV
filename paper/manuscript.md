# Evaluating the Reliability of Dynamic Traffic Information for Electric Vehicle Charging Accessibility: A Microscopic Simulation Study in Casablanca

**Authors:** [AUTHOR NAME], [AUTHOR NAME]  
**Affiliations:** [AFFILIATION]  
**Correspondence:** [EMAIL]  
**Status:** Draft for supervisor review — not submitted. Stage 05 decision: **DESCRIPTIVE-ONLY**.

## Abstract

Aggregate traffic measures are widely used to estimate travel times for routing and accessibility analysis, yet their fidelity for electric-vehicle (EV) multi-site charging access under microscopic traffic remains unclear. Using a Casablanca SUMO network, a documented partial Type2-compatible inventory, and 1237 matched isolated microscopic probe trips on a frozen 216-case primary panel, we find that causal edgeData predictions (F1) have large absolute errors (destination-balanced MAE ≈ 362 s) while a historical traversal baseline (F5) achieves ≈ 57 s. Reliability-weighted F6 and completed-traversal F4 improve on F1 but do not beat F5. Fresh causal routing (B3) does not improve experienced request-to-arrival times over historical BH (median −6 s). Energy remains non-binding at 30% continuation SOC. We recommend a modest measurement-validation report rather than an algorithmic contribution (`DESCRIPTIVE-ONLY`).

## 1. Introduction

Dynamic traffic information is often assumed to improve EV charging accessibility estimates. Prior project stages showed non-binding energy and failed routing gates; this final stage tests measurement reliability against microscopic journeys under a frozen protocol (216 primary cases; seeds 20261201/02).

## 2. Related work

See `reports/stage5/LITERATURE_POSITIONING_V5.md` and `references.bib`. Established components include accessibility order statistics, RCSP with energy labels, probe-based travel-time estimation, and shrinkage toward historical priors. This study’s distinct contribution is a controlled multi-site charging-access measurement validation with explicit causal/retrospective separation—not a claim of new optimization theory.

## 3. Methods

- Network/demand: Casablanca-SUMO published scenarios; seeds are RNG replications, not independent demand days.
- Vehicle: Dacia Spring representative, 26.8 kWh, α=0.117249 kWh/km, SOC 30%, margin 5%.
- Inventory: three Type2-compatible sites (partial); snap uncertainty sensitivity reported separately.
- Estimators F0–F6; policies B1/B2/B3/BH/BR as frozen in `configs/stage5.yaml`.
- Primary estimands: in-motion duration for estimator MAE; request-to-arrival for accessibility.
- Protocol: train F5 on seeds 20261211/12; calibrate F6 on 20261213; evaluate on 20261201/02.
- After material batch interference (median |Δ|≈524 s), all confirmatory probes use isolated one-trip SUMO runs.

## 4. Results

Historical Stage 04 audit (corrected): microscopic median duration contrast −1 s; Gate C remained FAIL at 77.5% pair coverage. Primary integrity 1800/1800 roles. Estimator dest-balanced MAE (s): F0 200, F1 362, F4 141, F5 57, F6 62. Diagnosis and mitigation screens fail under frozen thresholds (deadline disagreement 5.1%; F4/F6 lose to F5). B3−BH median request-to-arrival −6 s. Critical SOC medians ~0.37 (above 30%). Snap sensitivity: median |ΔT|≈0 s (max ~107 s). Spatial replication reported separately in `results/stage5/spatial_test/`.

## 5. Limitations

Partial inventory; synthetic demand; street-edge charger proxies; two evaluation seeds; shared network across spatial edges; no live outages or charging queues; no field EV validation.

## 6. Conclusion

Under this controlled Casablanca simulation, historical expected travel times outperform sparse causal edgeData for charging-access path timing, and fresh aggregate information does not improve experienced multi-site accessibility over a historical router. The study supports descriptive measurement documentation (`DESCRIPTIVE-ONLY`), not a mitigation or routing-algorithm claim.

## Data and code

Repository: https://github.com/ayoub-hanif-evrp/DART-EV.git  
Reproduce: see `reports/stage5/REPRODUCIBILITY.md`.
