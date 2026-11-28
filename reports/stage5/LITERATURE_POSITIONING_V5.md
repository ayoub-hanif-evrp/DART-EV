# Literature positioning V5

Verified: 2026-11-27 (independent WebSearch/WebFetch). Citations below match `paper/references.bib`.

## Verified anchor references

| ID | Verified title / authors | DOI or ID | Relevance to DART-EV Stage 5 |
|----|-------------------------|-----------|------------------------------|
| Bimpou & Ferguson 2020 | *Dynamic accessibility: Incorporating day-to-day travel time reliability into accessibility measurement* — Konstantina Bimpou, Neil S. Ferguson | [10.1016/j.jtrangeo.2020.102892](https://doi.org/10.1016/j.jtrangeo.2020.102892) | Reliability-aware accessibility deterrence; our F6 shrinkage and deadline k=2 order statistic speak to reliability, but we do not reproduce their gravity-model integration. |
| Lin et al. 2021 | *Impact of travel time uncertainties on modeling of spatial accessibility…* — Yan Lin, Christopher D. Lippitt, Daniel Beene, Joseph H. Hoover | [PMC10830160](https://pmc.ncbi.nlm.nih.gov/articles/PMC10830160/) / [10.1080/15230406.2021.1960609](https://doi.org/10.1080/15230406.2021.1960609) | Network / impedance-source uncertainty propagates to accessibility; supports reporting snap sensitivity and inventory limits honestly. |
| Rajan et al. 2021 | *Robustness Generalizations of the Shortest Feasible Path Problem for Electric Vehicles* — Payas Rajan et al. | [10.4230/OASIcs.ATMOS.2021.11](https://doi.org/10.4230/OASIcs.ATMOS.2021.11) | EV SFPP / buffer maps; our critical-SOC thresholds are descriptive analogues, not their Starting Charge Maps. |
| Dastpak et al. 2024 | *Dynamic routing for the EV shortest path problem with charging station occupancy information* | [10.1016/j.trc.2023.104411](https://doi.org/10.1016/j.trc.2023.104411) | Dynamic EV routing with occupancy; we do **not** model queues or OI updates. |
| Chen & Chien 2001 | *Dynamic freeway travel-time prediction with probe vehicle data: Link based versus path based* | [10.3141/1768-19](https://doi.org/10.3141/1768-19) | Link-sum vs path-based probe prediction; motivates comparing aggregate F1/F2 paths to microscopic probes. |
| Zheng & van Zuylen 2013 | *Urban link travel time estimation based on sparse probe vehicle data* | [10.1016/j.jtrc.2012.04.007](https://doi.org/10.1016/j.jtrc.2012.04.007) (PII S0968090X12000575) | Sparse probe inference on links; backdrop for sparse edgeData support / F4 completed traversals. |
| Kinchen et al. 2025 | *A United Framework for Planning Electric Vehicle Charging Accessibility* | [arXiv:2508.05827](https://arxiv.org/abs/2508.05827) | SUMO-based charging accessibility planning; positioning claim only if our measurement diagnosis is validated — they optimize siting, we audit traffic-field error. |

## Methods already established (not novel here)

- Resource-constrained shortest paths and energy budgets (standard EV routing literature; ATMOS 2021 line).
- Causal snapshot / historical travel-time fields (F1, F5) and reliability shrinkage (F6) as **estimator constructions**, not new mathematics.
- k-site time order statistics (T1/T2) for redundancy — facility-location / accessibility tradition.
- SUMO edgeData and vehroute outputs as documented in [SUMO edgeData](https://sumo.dlr.de/docs/Simulation/Output/Lane-_or_Edge-based_Traffic_Measures.html) and [SUMO vehroutes](https://sumo.dlr.de/docs/Simulation/Output/VehRoutes.html).

## What is distinct in this repository (if integrity gates pass)

Controlled microscopic **measurement-validation** study: same fixed routes scored under F0–F6, compared to matched low-penetration probe trips on a **partial** Type2 inventory in one SUMO demand replication — not citywide observed EV travel, not live charger status, not equilibrium assignment.

## Honest gap assessment

| Potential contribution | Status |
|---------------------|--------|
| Quantifying aggregate vs microscopic travel-time error on **charging-access** paths | **Conditional** — only if ≥90% valid primary probe accounting and prespecified diagnosis/mitigation screens pass on frozen outcomes. |
| Reliability-weighted edge fields (F6) improving routing | **Not supported** — F6 locked at λ=200, θ=60 on isolated calibration; primary MAE does not beat F5; operational BR−BH median 0 s. |
| Critical SOC explaining energy non-binding | **Supported descriptively** — SOC_fast thresholds stay below continuation SOC under documented surrogate (see `critical_soc_summary.json`). |
| Alternative snap sensitivity | **Supported as sensitivity** — modeled panel + microscopic 6-case replay (median Δ duration −22 s; max |Δ| 31 s). |
| Algorithmic / DTA novelty | **Not claimed** — DTA 2027 scope is time-dependent networks broadly, not proof of a new assignment algorithm. |

If diagnosis and mitigation screens both fail, the defensible gap narrows to a **reproducible negative measurement study** (sparse aggregate fields vs probes under inventory uncertainty), suitable as a short technical report rather than an optimization paper.

## Conference fit — DTA 2027 (verified 2026-11-27)

| Source | Short paper deadline | Symposium |
|--------|---------------------|-----------|
| [dta2027.org/key-dates/](https://dta2027.org/key-dates/) | **31 January 2027** | **9–11 June 2027**, Université Gustave Eiffel, Champs-sur-Marne, France |
| [dta2027.org/submissions/](https://dta2027.org/submissions/) | **31 January 2027** (same) | Formatting template “published soon” |

**Discrepancy note:** Prompt 05 V2 mentioned a possible **15 January 2027** short-paper date on key-dates. On 2026-11-27 both live pages state **31 January 2027** only; no 15 January date was found. Researchers should re-check before submission.

## Deliberately not cited

References that could not be independently verified with title, authors, year, and DOI/arXiv in this pass are omitted from `paper/references.bib` (no invented DOIs).