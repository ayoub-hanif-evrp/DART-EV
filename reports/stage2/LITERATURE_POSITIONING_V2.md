# Literature Positioning V2

Date: 2026-11-26. Extends Stage 01 `reports/LITERATURE_POSITIONING.md`.

## Closest prior work

| Theme | Representative | Overlap with DART-EV Stage 1–2 |
|-------|----------------|--------------------------------|
| Battery buffer / reserve | Huber et al., IEEE TITS (DOI 10.1109/TITS.2020.3027625) | Reserve-like SOC margin; not Casablanca dynamic SUMO |
| Robust feasible paths | ATMOS 2021 (DOI 10.4230/OASIcs.ATMOS.2021.11) | Feasibility under uncertainty; not k-site urban charging |
| Dynamic EV shortest paths | TRC 2023 (DOI 10.1016/j.trc.2023.104411) | Time-dependent EV SP; different energy/charging setting |
| Energy-constrained / resilient accessibility | Facility accessibility & k-nearest charging | Dual to energy reserve: time-to-k-sites under budget |

## Stage 2 implication

Corrected experiments test whether **same-k energy-routing headroom** exists under honest causal information. If not, the narrower DTA-relevant question is **time-dependent charging accessibility** (T_k under fixed energy budget) — descriptive accessibility under congestion, not a claim of a novel online algorithm from Stage 2 snapshot routing.

## Novelty risk

k=2 alone, a reserve formula, or a Casablanca case study does not establish algorithmic novelty. Any Stage 03 method must beat strong causal baselines with matched evaluation.
