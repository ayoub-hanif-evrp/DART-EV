# Literature matrix (STEP 03)

**Audit UTC:** 2026-12-12  
**Rule:** cite only verified bibliographic facts; mark access status honestly; **no first-ever / priority claim**.  
**Related historical note:** `docs/literature_and_novelty.md` (archived + live) remains a prior self-assessment; this matrix is the v2 research ledger.

Access codes: `FULL_TEXT` | `AUTHOR_PREPRINT` | `ABSTRACT_ONLY` | `RECORD_ONLY` | `NOT_CHECKED`

## Seed papers (master prompt)

| Source | Verified record | Access | Objective / output | Model & updates | Distinction from proposed DART-EV-Cert |
|---|---|---|---|---|---|
| He, Boland, Nemhauser & Savelsbergh, *Dynamic Discretization Discovery Algorithms for Time-Dependent Shortest Path Problems*, IJOC 34(2):1086–1114 | DOI `10.1287/ijoc.2021.1084`; pubsonline.informs.org; RePEc | `AUTHOR_PREPRINT` (optimization-online PDF inspected); publisher page verified | TDSP with duration / travel-time objectives; finite convergence of DDD on partially time-expanded networks | Piecewise-linear travel times; FIFO; waiting allowed in MDP/MTTP; iterative breakpoint refinement | Travel-time / duration objectives, not signed per-sample reserve+capacity thresholds; not distinct-site top-k; not forecast-revision repair of a fixed absolute deadline energy DAG. **Do not inherit continuous-time DDD certificates for energy.** |
| Pottel & Goel, *Scheduling activities with time-dependent durations and resource consumptions*, EJOR 301(2):445–457 | DOI `10.1016/j.ejor.2021.11.032`; arXiv `2008.04949` HTML/PDF available | `FULL_TEXT` (arXiv / author PDF) | Schedule a **fixed** activity sequence with time-dependent duration & resource; optional replenishment; EV routing evaluation use-case | DDD on partially time-expanded network; FIFO completion; cumulative resource ≤ Q | Fixed sequence (not alternative routing among distinct charging sites); resource is cumulative activity consumption, not ordered signed samples with intermediate reserve on a multi-path DAG; not multi-origin threshold index. |
| Baum, Sauer, Wagner & Zündorf, *Consumption Profiles in Route Planning for Electric Vehicles*, SEA 2017 | DOI `10.4230/LIPIcs.SEA.2017.19`; Dagstuhl DROPS PDF | `FULL_TEXT` | Energy-optimal paths / consumption **profiles** SoC↦cost; charging stops; CH+A* engineering | Signed edge costs with [0,M] clipping; static road graph; profiles between locations | Profile algebra is closest battery substrate. Output is path/profile between terminals, **not** ranked distinct-site minimum starting charge under absolute deadline on a time-expanded forecast DAG, and **not** batch repair under revisions. |
| Rajan, Baum, Wegner, Zündorf, West, Schieferdecker & Delling, *Robustness Generalizations of the Shortest Feasible Path Problem for Electric Vehicles*, ATMOS 2021 | DOI `10.4230/OASIcs.ATMOS.2021.11`; DROPS PDF | `FULL_TEXT` | Starting Charge Maps & Buffer Maps: SoC (or buffer) ↦ shortest **feasible** s–t path | Static SFPP generalizations; travel-time objective with SoC feasibility | Establishes per-OD starting-charge / buffer maps. Does **not** evaluate multi-site ranked thresholds, absolute shared deadline for many origins, or incremental rewiring of a fixed time expansion. |
| Zhang, Song, Li & Qin, *Efficient Top-k Nearest Neighbors Search in Dynamic Road Networks*, ICDE 2026 | DOI `10.1109/ICDE65706.2026.00146`; listed on ICDE 2026 accepted papers; IEEE Xplore record | `ABSTRACT_ONLY` (full IEEE text not obtained this audit) | Dynamic road/object top-k **network distance** kNN index with incremental maintenance | Lightweight per-vertex kNN; DP construction; object/road updates | Closest **dynamic top-k object** comparator by title. Score is travel distance/time on road networks, **not** signed battery thresholds. **No detailed algorithmic difference asserted beyond abstract-level scope.** |
| Ahmadi & Jalili, *A Fast Heuristic Search Approach for Energy-Optimal Profile Routing for Electric Vehicles* | arXiv `2512.01331`; AAAI 2026 DOI `10.1609/aaai.v40i43.41005`; AAAI OJS `41005` | `AUTHOR_PREPRINT` + venue record verified | Energy-optimal **profile** search (all initial energies) for one OD via multi-objective A* | Static large graphs; negative energy edges; profile dominance; no absolute deadline; no multi-site ranking; no forecast batch updates | Confirms modern profile routing. Dual problem to DART-EV’s ranked-site / deadline thresholds; not a drop-in comparator. |
| Lim, Giebener, Tsiotras, *Lazy Lifelong Planning…* (Lifelong-GLS) | arXiv `2105.12076`; IROS 2022 PDF (Georgia Tech) | `AUTHOR_PREPRINT` / author PDF | Incremental shortest-path replanning with **lazy** expensive edge evaluation | LPA* + GLS; positive edge weights; dynamic graphs | Inspires lazy evaluation / lifelong repair metaphors. Different objective (path cost), not monotone scalar requirement maps for distinct terminals under reserve. |
| Hammer, Khoo, Hicks & Foster, *Adapton: Composable, Demand-Driven Incremental Computation*, PLDI 2014 | adapton.org; author PDF | `FULL_TEXT` (author PDF) | Demand-driven incremental recomputation with demanded computation graphs | General PL / thunk dependency tracking | Conceptual dependency invalidation background only. Not a routing theorem; no EV resource semantics. |
| EV robust/stochastic routing & conformal risk control (class) | e.g. Dastpak et al. TRC 2024 DOI `10.1016/j.trc.2023.104411` (record previously verified in repo literature note) | Mixed; Dastpak `RECORD_ONLY` / abstract lineage in historical note | Occupancy, queues, stochastic travel, risk budgets | Richer operational uncertainty | Separates **deterministic model certificates** from **statistical / operational reliability**. Out of STEP 03–05 mathematical scope. |

## Additional closer work already in historical review (reconfirmed status)

| Source | Access this audit | Role vs DART-EV-Cert |
|---|---|---|
| Mahmoudi et al. space-time accessibility / hyper-prisms | Historical note: article + dissertation method | All-site resource accessibility analogue; not signed clipping + multi-site witness repair |
| Ramalingam & Reps incremental SSSP | Historical note: TR PDF | Dependency repair ancestry; additive distances |
| Yang et al. / Li et al. time-dependent top-k facilities | Historical note: full articles cited | Top-k by travel time, not battery |
| Ahmadi, Raith & Jalili ESA 2025 RCSP | Historical note: DOI `10.4230/LIPIcs.ESA.2025.97` | Point-to-point RCSP; additive vectors ≠ per-sample reserve |

## Novelty / gap statement (hypothesis, not claim)

**Hypothesized gap (to be tested in Steps 04–11, not asserted as invention):**

> Compute and maintain, under deterministic forecast revisions on a shared finite time-expanded energy DAG, **certified** exact or bounded-error **distinct-site** minimum starting-resource thresholds (with witnesses / known-charge decisions), **without necessarily materializing the entire fine-resolution reference graph**.

Components that are **not** claimed as new: consumption-profile algebra (Baum et al.), starting-charge maps (Rajan et al.), DDD for time/resource on fixed sequences or TDSP (He et al.; Pottel & Goel), dynamic distance kNN (Zhang et al. abstract), incremental/lazy search frameworks (Lifelong-GLS, Adapton), or original DART-EV exact top-k compression on a fully built graph.

**Blockers:** ICDE 2026 full text not obtained (`ABSTRACT_ONLY`). Some Elsevier/IEEE paywalled articles beyond seeds not exhaustively re-downloaded. A stronger priority claim would require broader full-text coverage and independent review.

## Search record (this session)

- DOI / publisher lookups for each seed DOI above  
- ICDE 2026 accepted-papers page for Zhang et al.  
- arXiv/AAAI for Ahmadi & Jalili  
- Dagstuhl DROPS PDFs for Baum et al. and Rajan et al.  
- Author PDFs for He et al. (optimization-online), Lifelong-GLS, Adapton  
