# Manuscript verification and internal peer review

The review target is a provisional DTA 2027 short paper about the experienced decision value of traffic information. The scientific evidence remains pinned to accepted P5 commit 184dd1e350c696ae04fd0a9ab5c9481f436a7af4 and results ID 0aa0318a6a6a6ff60c1215e92cbe015a8ef313946c6ced2b43bbde3f4278a9d2.

## Compilation and evidence verification

| Check | Result |
|---|---|
| Manuscript build | Tectonic 0.16.9 with BibTeX 0.99d generated six A4 pages. Thirteen bibliography items, three main vector figures, one main table and the numbered equations resolved. The temporal figure is supplied as a fourth vector PDF in the supplement. |
| Logs and layout | The final LaTeX and BibTeX logs contain no unresolved citations or references, missing figures, or overfull or underfull box diagnostics. Every page was rasterized and inspected for figure and caption legibility, clipping, equation layout and page breaks. Tectonic emitted a Windows Fontconfig notice and completed using bundled fonts with the selected OT1 encoding. |
| Clean checkout | A fresh sparse clone of 0149872fb2db61cd3efcf332d16c3e6ff8e94b5c regenerated the three table files, verified all four vector inputs and rebuilt an identical PDF. The canonical LF checkout stayed clean before and after the rebuild. An earlier CRLF checkout also rebuilt an identical PDF and showed newline-only status changes after table regeneration. |
| PDF digest | SHA-256 27aafe183fefc8b6548a283981b0aa8d9fcc5d699e1ba41145b7518684c055f7. The clean build used SOURCE_DATE_EPOCH 1795910000 and Tectonic deterministic mode with the cached bundle. |
| Numerical checks | The checker subtracted recurring from disrupted benefit for each of the 20 draws and reproduced the +11.15 s interaction, [7.75, 14.55] interval and 20 positive draw values. It cross-checked arm decomposition, exploratory contrasts, method ordering, corridor means and SD ratio, and the two low-SOC denominators from the frozen CSVs. Headline values and the one-site interval were checked in the PDF text layer. |
| Evidence preservation | The full 45-file P5 manifest passed in both the workspace and clean clone. All 43 frozen P4 Git blobs match across the lock, P4, P5 and P6. The paper copies match four P5 vector hashes. P6 generated zero confirmatory simulation runs. |

The initial draft used seven pages. Adjusting float placement and retaining the timing figure in the supplement produced the six-page version. Author details were omitted for the independent review copy and require researcher input before any submission.

## Bibliography and literature check

Checked on 29 November 2026. The 13 cited works have DOI records. The checks used publisher-deposited Crossref or DataCite metadata and the primary publisher records for the Dagstuhl proceedings, Zenodo dataset and SUMO citation. Issue year is used for the journal bibliography. Dastpak et al. is the 2024 volume record despite the DOI string containing 2023. The SUMO entry follows the simulator team's published reference and author order.

| Reference | Publication metadata | Use in the manuscript |
|---|---|---|
| Levinson (2003) | Transportation Research Part C 11(1), 75–87. [Publisher DOI](https://doi.org/10.1016/S0968-090X(02)00023-2) | Early study of the value of real-time guidance in recurring and nonrecurring traffic. Establishes precedent for the comparison. |
| Chien and Kuchipudi (2003) | Journal of Transportation Engineering 129(6), 608–616. [ASCE DOI](https://doi.org/10.1061/%28ASCE%290733-947X%282003%29129%3A6%28608%29) | Closest prediction precedent. The present study carries the forecasts through to experienced decisions, with the two primitives crossed with information source. |
| Chabini (1998) | Transportation Research Record 1645(1), 170–175. [Publisher DOI](https://doi.org/10.3141/1645-21) | Dynamic shortest-path formulation motivates distinguishing conditions at observation from those at link entry. |
| Güner, Murat and Chinnam (2012) | Computers & Operations Research 39(2), 358–373. [Publisher DOI](https://doi.org/10.1016/j.cor.2011.04.012) | Close operational predecessor for incident and recurring conditions and real-time ITS guidance. Its focus is dynamic routing. This study evaluates a frozen departure decision and realized bounded set regret. |
| Levering et al. (2022) | Transportation Research Part B 160, 97–124. [Publisher DOI](https://doi.org/10.1016/j.trb.2022.04.001) | Close dynamic stochastic routing comparison. Their recourse while driving differs from the fixed-departure scoring problem here. |
| Elmachtoub and Grigas (2022) | Management Science 68(1), 9–26. [INFORMS DOI](https://doi.org/10.1287/mnsc.2020.3922) | Established decision-loss framework. The paper evaluates fixed estimators using a bounded experienced loss. |
| Baum et al. (2019) | Transportation Science 53(6), 1627–1655. [INFORMS DOI](https://doi.org/10.1287/trsc.2018.0889) | Formal energy-feasible paths and charging stops. The present study's smaller access problem uses a distance surrogate and a fixed menu. |
| Graf, Harks and Palkar (2022) | ATMOS, OASIcs 106, 6:1–6:15. [Dagstuhl record](https://drops.dagstuhl.de/entities/document/10.4230/OASIcs.ATMOS.2022.6) | Energy-feasible dynamic equilibrium and EV range. The present estimand conditions on a given background load and an individual probe. |
| Dastpak et al. (2024) | Transportation Research Part C 158, 104411. [Publisher DOI](https://doi.org/10.1016/j.trc.2023.104411) | Closest EV-information comparison. Their observations concern charging-station occupancy and routing recourse, whereas this experiment observes road traffic and evaluates approach alternatives to fixed site proxies. |
| Zhang and Cao (2025) | Journal of Transport Geography 129, 104438. [Publisher DOI](https://doi.org/10.1016/j.jtrangeo.2025.104438) | Evidence about calculated, perceived and prospective access. The study here has a deliberately narrower route-level interpretation. |
| Li et al. (2026) | Journal of Transport Geography 137, 104817. [Publisher DOI](https://doi.org/10.1016/j.jtrangeo.2026.104817) | Uses time-varying travel inputs to study charging accessibility and infrastructure distribution. The fixed menu here isolates a comparison of operational information strategies without optimizing facility locations. |
| Lopez et al. (2018) | IEEE ITSC, 2575–2582. [IEEE DOI](https://doi.org/10.1109/ITSC.2018.8569938) · [SUMO citation](https://sumo.dlr.de/docs/Publications.html) | Microsimulation method and provenance. |
| Attioui (2026) | Zenodo dataset, version 2.2. [DataCite DOI](https://doi.org/10.5281/zenodo.21794792) | Exact network and source demand release. |

## Scientific self-review

| Review question | Assessment |
|---|---|
| Is the contribution distinct from close precedents? | The design measures the current-versus-historical interaction separately from the primitive, on experienced minimax regret for distinct-site choices. It holds the candidate geometry fixed and tests both the strongest historical comparator and downstream timing. Enumeration, minimax scoring, energy-feasible routing and traveler-information value have clear precedents. |
| Is the design credible and transparently reported? | The methods specify a separate developmental failure, fresh early pilot and locked evaluation. Each inference unit is a synthetic draw with a matched pair of environments. The cutoff, request time and independent reconstruction bind the issued forecasts to data available before each injection. |
| Is the statistical interpretation balanced? | The single confirmatory interval is positive and wholly below 30 s. The one-site sensitivity and additional post-confirmatory contrasts keep their distinct labels. The raw execution count and repeated origin–draw cases do not substitute for the 20 draw-level replications. Unadjusted secondary intervals and the conditional population are stated. |
| Are baselines and error metrics fair? | All policies use the same candidates, information cutoff convention, internal allowance and fallback. H-T is competitive and has lower recurring regret than C-A. Both current primitives have higher route MAE. Forecast error is keyed to in-motion time and experienced regret to the request clock. |
| Does the timing result overstate causality? | Both approaches have the same mean penalty and different variability. The discussion allows jointly varying route geometry, traffic and entry times, plus differences in support and pooling between historical and current strategies. The selected-loss identity is a numerical cross-check within case. |
| Is EV relevance evidenced? | The energy constraint changes the feasible site set at low SOC and all origins remain eligible at 30%. The reserve uses a distance-based surrogate. The inference concerns road access to street-level proxies. Charging service, outage and joint reliability claims require evidence outside this study. |
| Is the external validity explicit? | The five fixed origins, three partial-inventory site proxies, one cutoff, one intervention and one synthetic rush-hour demand pattern delimit scope. The experiment supports no field-calibrated reduction or network-wide equilibrium inference. |
| Is this suitable for DTA review? | The paper uses observed entry clocks to connect time-dependent traffic states to an experienced individual route decision. The practical effect is modest and site/congestion scope is limited. The venue's official format and author instructions remain open. |

The [traceability table](CLAIM_TRACEABILITY.md) maps every main result to its frozen file and independent statistical unit. The paper omits operational savings and general superiority claims. The scientific interpretation is ready for external peer review within the frozen conditional panel.
