# Supplementary methods and reproducibility

This supplement accompanies *Beyond Travel-Time Prediction Accuracy: The Decision Value of Traffic Information for Redundant EV Charging Access*. It documents the estimators, evaluation panel and archive access for independent review.

## Design and execution

The simulation uses the road geometry and morning rush-hour demand from Casablanca-SUMO v2.2. The release contains synthetic demand archetypes on an OpenStreetMap road network. The 20 evaluation realizations perturb the departure times on the same 6,000-vehicle rush-hour route plan with independent bounded jitter up to 45 s and independent SUMO behavior seeds. Each draw's generated demand, behavior seed and evaluation menu are held fixed between the recurring and disrupted arms. Separate seed namespaces identify the four training realizations, the developmental pilots and the confirmatory evaluation. [Casablanca-SUMO release](https://doi.org/10.5281/zenodo.21794792) · [OpenStreetMap attribution and licence](https://www.openstreetmap.org/copyright) · [P4 protocol](../../reports/stage5_1/P4_PROTOCOL.md) · [P4 lock and demand design](../../results/stage5_1/p4/lock.json)

The initial developmental pilot met the inherited manipulation criteria in 3/3 draws at the early cutoff and 0/3 at the late cutoff. The controlled revision retained only the early window. It passed the early gate on three fresh pilot draws and was locked before the 20 confirmatory draws. The confirmatory assessment retained every draw, including the one that fell below the descriptive manipulation thresholds. The training, pilot and evaluation stages support different questions. [Failed late-window pilot](../../reports/stage5_1/P3_MANIPULATION_CHECK.md) · [Early-window pilot](../../reports/stage5_1/P3_R1_PILOT_RESULTS.md) · [Evaluation control reconstruction](../../results/stage5_1/p5/control_reconstruction.json)

The candidate menu is 28 frozen legal routes from five origins to street endpoints for the three charging-site proxies Afriquia, Marina and Massira. Their curated compatibility establishes the scope of modeled access. It does not measure whether charging service was available at any arrival. The two exposed origins and three comparison origins were fixed before confirmatory outcomes. The 781.27 m disruption covers 27 lanes on nine external edges. It keeps lane vehicle permissions and applies a 9.723 m/s maximum speed from 1020 to 3900 s before restoration. Continuing no-probe controls include observed recovery. [Inventory-backed geometry and candidate design](../../reports/stage5_1/P2_DESIGN_EVIDENCE.md) · [Network points](../../results/stage5_1/p5/map_sites.csv) · [Geometry vertices](../../results/stage5_1/p5/map_edges.csv)

Each draw and environment has one no-probe control stopped at 1440 s and one continuing control. Current data end at the stopped control. A separate SUMO replay from time zero injects each probe at the 1500 s request. At this time the observed state matches the corresponding continuing control exactly by the recorded fingerprints of the simulator state, prior event frames and causal cutoff records. This matching is within each environment. Probe-specific physical interactions and stochastic evolution can then produce different trajectories. In-motion time runs from physical departure to arrival; the experienced regret uses request to arrival. Both actual clocks include experienced traversal of internal connectors and any junction dwell. The blocked and censored fixture made those adjudications testable, and all 1,120 campaign probes had valid arrivals. [Independent audit](../../reports/stage5_1/INDEPENDENT_AUDIT.md) · [Run ledger](../../results/stage5_1/p5/raw_run_ledger.csv)

## Estimator support and decision conventions

- **A, aggregate speed.** For each eligible source edge-window, the reader collects full 60 s edge-data bins contained in [1140, 1440] s. Eligibility requires at least 30 sampled vehicle-seconds. The estimator divides the external edge length by the vehicle-second weighted mean speed with a 0.5 m/s lower floor.
- **T, completed traversals.** A verified full external-edge traversal must exit in (1140, 1440] s, with causal event and route evidence. The window contributes when it contains at least three such traversals. The estimator is the pooled arithmetic mean of eligible observed traversal durations.
- **H and C.** The H variants pool supported observations from up to four recurring training edge-windows, while C uses the single matched current edge-window. Pooling sums the corresponding weights across eligible data. All four share nominal free-flow fallback on unsupported edges, and F0 applies nominal free flow everywhere. All strategies add the same route-specific free-flow allowance for legal internal connectors. This predicts motion time with a static allowance for internal links. It does not convert an observed upstream time bin into a forecast for the future clock at each downstream link.
- **Feasible sets.** The capacity is 26.8 kWh, distance rate is 0.117249 kWh/km and reserve is 5% SOC. The primary eligibility distance includes external links and internal connectors, with sensitivities using the same frozen routes and external links only. There is no measured per-trip energy. The primary 30% SOC and the 8%, 10% and 15% sensitivities are unchanged.
- **Loss and ties.** The decision chooses the lowest maximum forecast among all eligible sets of two routes at distinct sites. Sorted site and path identifiers decide ties. A prespecified sensitivity inserts the lower member forecast as an additional tie key. For a verified arrival the restricted request loss is the minimum of 1800 s and request-to-arrival time. Verified right-censoring is assigned the 1800 s bound. Missing or invalid loss evidence leaves an interval of [0, 1800] s. Loss and regret are undefined for origin–SOC menus without enough distinct sites. The complete primary panel allowed the exact oracle and selected loss for each case.
- **Inference.** Each evaluation draw contributes one interaction after averaging the five origins and the two primitives. The same-arm oracle is common to H and C at a fixed choice size, origin and SOC. Subtracting H and C regrets cancels that oracle. The primary standard deviation is 7.26 s across draws. Intervals use 19 degrees of freedom and the registered bootstrap uses 10,000 draw-level resamples with seed 524001 and repetition multiplicities preserved.

The fallback-length shares are 38.0%, 35.6%, 46.4% and 40.6% in recurring traffic for H-A, H-T, C-A and C-T respectively, and about the same under disruption. Common support is 47.5% of paired route length in recurring traffic and 47.3% under disruption. A sensitivity using one historical draw gives an interaction of +11.15 s. A common H-T fallback gives +10.1 s and the lexicographic sensitivity gives +10.9 s. These comparisons probe the consequences of changes to the registered information rules while retaining the same observed panel. The design leaves information age, historical aggregation and sampling support entangled. [Method comparison and support](../../results/stage5_1/p5/method_comparison.csv) · [Prespecified sensitivities](../../results/stage5_1/p5/verified_tables.json) · [SUMO edge-output definitions](https://sumo.dlr.de/docs/Simulation/Output/Lane-_or_Edge-based_Traffic_Measures.html)

## Supplementary results and captions

**Table S1. Mean whole-route in-motion absolute error and experienced two-site regret.** All entries are seconds. MAE gives equal weight to origin and draw with 560 eligible route records per environment. Regret uses 100 eligible origin–draw cases per environment at 30% SOC. Independent sample size is 20 draws. The per-method table fragment is rendered from the locked numerical source. [Generated TeX rows](tables/estimators.tex) · [Machine-readable values](../../results/stage5_1/p5/method_comparison.csv)

| Method | Recurring MAE | Recurring regret | Disrupted MAE | Disrupted regret |
|---|---:|---:|---:|---:|
| H-A | 95.2 | 50.8 | 105.8 | 61.0 |
| H-T | 108.9 | 20.2 | 119.8 | 28.5 |
| C-A | 111.5 | 35.5 | 112.3 | 28.2 |
| C-T | 125.5 | 20.2 | 127.3 | 23.7 |
| F0 | 247.7 | 54.6 | 260.2 | 67.1 |

**Table S2. Modeled two-site feasibility by distance convention.** The first denominator is five fixed origins. The second is 100 paired origin–draw cases. Repeated feasibility across draws is a consequence of static eligibility. [Source counts and origin IDs](../../results/stage5_1/p5/soc_feasibility.csv)

| Departure SOC | Connector-inclusive origins and cases | External-only origins and cases |
|---|---|---|
| 8% | 1/5 and 20/100 | 3/5 and 60/100 |
| 10% | 4/5 and 80/100 | 5/5 and 100/100 |
| 15% | 5/5 and 100/100 | 5/5 and 100/100 |
| 30% | 5/5 and 100/100 | 5/5 and 100/100 |

**Figure S1. Different variability at later corridor entry.** The two shortlisted routes for each approach are averaged within draw. Thin lines join the same draw's observation across approaches. Diamonds show the identical mean experienced penalty (41.75 s) at the two approaches. The labels report the draw standard deviations and time from the observation cutoff to corridor entry in seconds. Differences also reflect route geometry and traffic evolution. [Vector figure](figures/04_corridor_variability.pdf) · [Source draw table](../../results/stage5_1/p5/corridor_draws.csv)

The additional two-site minus one-site and exposed-minus-comparison contrasts were calculated after confirmatory evaluation by subtraction within draw. The origin concentration is descriptive. Fixed site access, strategy performance and actual approach behavior give the comparisons their meaning. Different menus and alternative energy or choice models would define different estimands. [Contrast data](../../results/stage5_1/p5/contrasts.csv) · [Claim-to-evidence traceability](CLAIM_TRACEABILITY.md)

## Reproduce the package without running SUMO

From the repository root with Python 3.11 or 3.12, verify the P5 suite and generate the paper tables and figure copies. The second script uses the Python standard library and validates the source evidence against its manifest before writing. Using the verification flag checks the copies without writing.

    python scripts/stage5_1_p5_manifest.py --verify
    python paper/stage5_1/build_tables.py
    python paper/stage5_1/build_tables.py --verify
    cd paper/stage5_1
    tectonic --keep-logs --keep-intermediates main.tex

For the recorded deterministic build with Tectonic 0.16.9, set SOURCE_DATE_EPOCH to 1795910000 and add the options below. A first build may need access to the normal Tectonic package bundle. The clean-checkout test used canonical LF endings for generated TeX fragments.

    tectonic -C -Z deterministic-mode --keep-logs --keep-intermediates main.tex

The Python requirements for the full evidence environment are pinned in the repository. The P5 renderer regenerates the underlying figures from its compact data and may be run in a separate copy. The article takes the four original P5 vector files byte for byte. The accepted P5 results ID is 0aa0318a6a6a6ff60c1215e92cbe015a8ef313946c6ced2b43bbde3f4278a9d2. [P5 manifest](../../results/stage5_1/p5/results_manifest.json) · [Figure sources and renderer](../../results/stage5_1/p5/figures/README.md) · [Python requirements](../../pyproject.toml)

## Independent raw evidence access

The public GitHub witness package contains the registered raw sample, original forecast evidence and process manifests. The complete 11.87 GB archive in the research workspace holds every run record, including the underlying historical observations. For full validation, obtain the checksum-verified archive through an authorized research review copy. Verify the complete archive and use the standalone P5 readers. The verified package reconstructs route clocks, predecision state equality, causal issuance, every selection and draw-level uncertainty offline. The report records the earlier restoration, endpoint and failure/censoring fixtures. These checks address simulator and reporting integrity while using the same frozen campaign. [Full raw archive index](../../results/stage5_1/p4/full_archive_index.json) · [Public witness assembly and sampling scope](../../reports/stage5_1/P4_REPRODUCIBILITY.md) · [Full audit commands](../../reports/stage5_1/P5_REPRODUCIBILITY.md) · [Audit history](../../reports/stage5_1/PROGRESS.md)
