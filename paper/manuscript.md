# Evaluating the Reliability of Dynamic Traffic Information for Electric Vehicle Charging Accessibility: A Microscopic Simulation Study in Casablanca

**Authors:** [AUTHOR NAME], [AUTHOR NAME]  
**Affiliations:** [AFFILIATION]  
**Correspondence:** [EMAIL]  
**Status:** Draft for supervisor review — not submitted. Stage 05 decision pending final primary/spatial isolated probe completion.

## Abstract

Aggregate traffic measures are widely used to estimate travel times for routing and accessibility analysis, yet their fidelity for electric-vehicle (EV) multi-site charging access under microscopic traffic remains unclear. Using a Casablanca SUMO network, a documented partial Type2-compatible inventory, and matched microscopic probe trips, we quantify when causal edgeData fields (F1), completed-traversal estimators (F4), historical baselines (F5), and reliability-weighted shrinkage (F6) agree with experienced journey times and accessibility decisions. Policies B1–B3 and historical BH / reliability-weighted BR isolate site choice, route choice, and the value of fresh information beyond typical congestion. Energy remains non-binding at the representative 30% continuation SOC under the modeled surrogate. Final quantitative screens and publication recommendation are reported in `reports/stage5/FINAL_DECISION.json` after the isolated-probe campaign.

## 1. Introduction

[To be finalized with verified primary-panel denominators.]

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

Historical Stage 04 audit (corrected): microscopic median duration contrast −1 s; Gate C remained FAIL at 77.5% pair coverage. Critical SOC medians ~0.37 (above 30%). Snap sensitivity: median |ΔT|≈0 s with isolated max ~107 s. Primary/spatial isolated-panel tables: see `results/stage5/primary_test/` and `spatial_test/` after campaign completion.

## 5. Limitations

Partial inventory; synthetic demand; street-edge charger proxies; two evaluation seeds; shared network across spatial edges; no live outages or charging queues; no field EV validation.

## 6. Conclusion

[Filled after FINAL_DECISION screens.]

## Data and code

Repository: https://github.com/ayoub-hanif-evrp/DART-EV.git  
Reproduce: see `reports/stage5/REPRODUCIBILITY.md`.
