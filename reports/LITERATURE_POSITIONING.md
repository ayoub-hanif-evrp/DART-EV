# Literature positioning (Stage 1)

**Search freeze date:** 2026-11-25 (UTC).  
**Purpose:** Support an honest DTA 2027 short-paper opportunity assessment for DART-EV. This note records what was checked, what the project can claim, and what it cannot.

---

## Target venue scope (DTA 2027)

The **11th International Symposium on Dynamic Traffic Assignment (DTA 2027)**, Université Gustave Eiffel, 9–11 June 2027, invites work on dynamic traffic assignment, route choice under time-varying conditions, and related simulation-based transport modeling. Short-paper deadline verified in-repo on 2026-11-25: **31 January 2027** (subject to official updates).

**Fit for DART-EV Stage 1:** Time-dependent edge costs from microsimulation, single-vehicle route choice under congestion, and energy-feasibility / charging-site redundancy are within the intellectual neighborhood of DTA. **Mis-fit:** This repository does not solve a dynamic user equilibrium, a system-optimal assignment, or a fleet charging dispatch model. Stage 1 is a **frozen numerical feasibility pilot** on a fixed site inventory, not a DTA solver.

---

## Anchor references (DOI-verified 2026-11-25)

| DOI | Verified title / identity | Relevance to DART-EV |
|-----|---------------------------|----------------------|
| [10.1109/TITS.2020.3027625](https://doi.org/10.1109/TITS.2020.3027625) | Huber, Bogenberger & Van Lint, *Optimization of Charging Strategies for Battery Electric Vehicles Under Uncertainty*, IEEE T-ITS 23(2):760–776 | Dynamic **energy buffer** sizing for robust constrained shortest-path charging; closest conceptual ancestor to safety margin `b` + reserve semantics. Uses imperfect traffic predictions; simulation risk &lt; 0.5% under test settings—not transferable numerically to Casablanca. |
| [10.4230/OASIcs.ATMOS.2021.11](https://doi.org/10.4230/OASIcs.ATMOS.2021.11) | Rajan, Baum, Wegner & Zündorf, *Robustness Generalizations of the Shortest Feasible Path Problem for Electric Vehicles*, ATMOS 2021 | **Starting Charge Maps** and **Buffer Maps**—k-th style robustness over initial SoC / minimum SoC. Closest **algorithmic** parallel to order statistics over feasible paths; DART-EV uses site-level **A_k** over continuations, not their charging-function algebra. |
| [10.1016/j.trc.2023.104411](https://doi.org/10.1016/j.trc.2023.104411) | Kullman et al., *Dynamic routing for the Electric Vehicle Shortest Path Problem with charging station occupancy information*, TR-C 158, 104411 | **Time-varying** EV routing with queues and real-time occupancy; MDP + reoptimization. Strong on **dynamic CS conditions**; DART-EV Stage 1 has **no queues, no occupancy, no charging time**. |
| [10.3390/su18199742](https://doi.org/10.3390/su18199742) | Demirci, *Context-Aware Risk-Constrained Routing for Battery Electric Vehicles: Probabilistic Range and Arrival-Time Assurance in Dense Urban Networks*, *Sustainability* 18(19):9742, 2026 | Chance-constrained reserve + coupled ETA–energy scenarios; dense urban focus. **Different problem:** probabilistic semi-synthetic replay, no fixed public-site redundancy statistic; still a **reviewer magnet** for “why not chance constraints?” |
| [10.3390/wevj17090457](https://doi.org/10.3390/wevj17090457) | Khan, Ullah, Gruosso & Habib, *Resilience-Oriented Predictive Energy Management and Route Adaptation for Long-Distance Electric Vehicles Under Charging Infrastructure and Road Network Uncertainties*, *World Electric Vehicle Journal* 17(9):457, 2026 | **Resilience** framing under infrastructure/network uncertainty; long-distance, predictive energy management. Vocabulary overlaps (resilience, redundancy) but **not** the same k-site continuation witness used here. |

---

## Search log (2026-11-25)

Queries executed via publisher pages, Crossref-style DOI resolution, Zenodo/Mendeley landing pages, and web search (not a systematic bibliometric export):

1. `dynamic traffic assignment electric vehicle energy constraint` (2024–2026)
2. `time-dependent EV routing charging station reachability`
3. `charging infrastructure redundancy alternative site routing BEV`
4. `Casablanca SUMO traffic simulation Morocco dataset`
5. `ATMOS shortest feasible path electric vehicle`
6. `Huber battery buffer constrained shortest path 10.1109/TITS.2020.3027625`
7. `occupancy indicator EV shortest path 10.1016/j.trc.2023.104411`

**Casablanca / Morocco data & simulation (independent of anchor DOIs):**

- **Attioui, Casablanca-SUMO v2.2** — [10.5281/zenodo.21794792](https://doi.org/10.5281/zenodo.21794792), CC BY 4.0. Central Casablanca (~10.6 × 9.9 km), five one-hour demand archetypes, synthetic annual table; network built with **netconvert 1.26.0**. Used as the **only** road network and scenario definitions in this pilot.
- **Rouky & Bousouf (2023)** — [10.17632/8hj76bpzpv.1](https://doi.org/10.17632/8hj76bpzpv.1), CC BY 4.0. Traffic analysis workbook for Casablanca; supports auxiliary validation context, **not** SUMO demand calibration in Stage 1.

**Emerging themes (2024–2026, non-exhaustive):** Physics+ML energy predictors with explicit risk (e.g. Demirci 2026); dynamic EVSPP with **live CS state** (Kullman et al.); robust SFPP generalizations (ATMOS line); Casablanca-specific **synthetic** microsimulation benchmarks (Attioui). Few papers combine **DTA-scale time-varying urban networks**, **Morocco geography**, and **verified sparse public charging** in one reproducible artifact—most work remains US/EU network instances.

---

## Closest comparison to DART-EV Stage 1

**Closest conceptual cluster:** Constrained / shortest **feasible** EV paths with **energy reserve** (Huber buffer; Rajan SCM/BM; Demirci chance constraint on arrival reserve).

**Closest operational difference:** DART-EV Stage 1 defines **R_k = b·C_usable + A_k**, where **A_k** is the **k-th smallest** energy to reach any **distinct snapped public site** from the route destination under **causal** time-dependent costs, and checks **prefix** energy along the chosen path with a **nonnegative linear surrogate** E = α·km + P_aux·h. No charging decisions, no station queues, no equilibrium.

**Not the closest (but reviewers will cite):** Kullman et al. (dynamic occupancy)—unless Stage 2+ adds CS dynamics.

---

## What we can and cannot claim (Stage 1)

| Can claim (with artifacts) | Cannot claim |
|----------------------------|--------------|
| Reproducible **feasibility audit** on Attioui network + fixed site list | **Novelty** from **k = 2** alone (order-statistic redundancy is standard in robust routing) |
| **Causal** vs **retrospective (H)** policy separation in the pilot | **Full DTA** or **dynamic equilibrium** |
| Descriptive **G5** spatial spread of A₂ − A₁ if gates are run on real outcomes | That Casablanca-SUMO traffic is **empirically calibrated** to 2026 field counts |
| Independent **energy probe** fit (when `results/stage1/energy/` validation exists) | Operational guarantees that sites are **open** or **available** |
| Single-vehicle route choice under **frozen** background SUMO edge times | That sparse EV probes are strictly **price-taking** in SUMO (must check if contradicted) |

Pilot **gate numerators/denominators** are intentionally **not** stated here; they belong in generator output from `dart_ev.cli report` once `pilot_outcomes.*` exist.

---

## Likely reviewer objections

1. **“This is not DTA.”** — Acknowledge: assignment is **simulation-based route choice** on exogenous time-varying costs, not an equilibrium formulation.
2. **“Why not stochastic/chance constraints?”** — Point to Demirci (2026) and Huber (2020); Stage 1 uses a **deterministic witness** for transparent G2–G6 gates.
3. **“Only four chargers?”** — Document extent clipping (Morocco Mall, Hay Hassani **outside** network bbox); honesty about **data-limited** Casablanca public inventory.
4. **“Linear energy model.”** — Separated probe validation path; surrogate is **pilot nonnegative**, not a drivetrain model.
5. **“FIFO / time-dependent costs.”** — Documented limitation: bins may violate FIFO; **sequential replay** only validates frozen paths.
6. **“k=2 redundancy is trivial.”** — Agreed; any paper must hinge on **traffic-dependent Δ(A₂−A₁)** and **policy F vs T**, not on k alone.

---

## Novelty posture (honest)

- **k = 2** is a **sensitivity knob**, not a contribution by itself.
- Potential contribution space (Stage 2+, **if** gates support it): coupling **time-varying urban congestion** (Casablanca archetypes) with **site-level continuation redundancy** witnesses under **causal** information, in a **data-audited** Morocco instance.
- **No** claim that Stage 1 already delivers a new routing algorithm—only infrastructure to test whether **headroom** exists for one.

---

## Bibliography (anchor set only)

```text
Demirci, O.K. (2026). Context-Aware Risk-Constrained Routing for BEVs. Sustainability, 18(19), 9742. https://doi.org/10.3390/su18199742
Huber, G., Bogenberger, K., & Van Lint, H. (2022). Optimization of Charging Strategies for BEVs Under Uncertainty. IEEE T-ITS, 23(2), 760–776. https://doi.org/10.1109/TITS.2020.3027625
Khan, B., et al. (2026). Resilience-Oriented Predictive Energy Management and Route Adaptation. World Electr. Veh. J., 17(9), 457. https://doi.org/10.3390/wevj17090457
Kullman, F., et al. (2024). Dynamic routing for the EVSPP with CS occupancy information. TR-C, 158, 104411. https://doi.org/10.1016/j.trc.2023.104411
Rajan, P., et al. (2021). Robustness Generalizations of the SFPP for EVs. ATMOS 2021, 11:1–18. https://doi.org/10.4230/OASIcs.ATMOS.2021.11
Attioui, M. (2026). Casablanca-SUMO v2.2. Zenodo. https://doi.org/10.5281/zenodo.21794792
Rouky, M., & Bousouf, N. (2023). Dataset for traffic analysis in Casablanca, Morocco (v1). Mendeley Data. https://doi.org/10.17632/8hj76bpzpv.1
```