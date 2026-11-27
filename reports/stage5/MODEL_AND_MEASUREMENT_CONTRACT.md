# Model and measurement contract (Stage 5)

## Scientific question

How accurately do **aggregate traffic-derived travel-time fields** represent **time and reliability of access** to compatible charging sites when checked against **matched microscopic SUMO trips** on the same physical routes?

## Estimands

| Estimand | Definition | Primary use |
|----------|------------|-------------|
| **Request-to-arrival accessibility** | `arrival_actual − requested_departure` (includes insertion delay). For k=2 selected pair: **max** over valid primary/secondary role outcomes. | Primary accessibility decision endpoint, deadline success, B3 vs BH operational contrasts |
| **In-motion duration** | SUMO `duration` (depart→arrival in motion). For k=2: max over roles. | Estimator MAE (F0–F6), calibration objective, diagnosis |
| **Insertion delay** | `depart_actual − requested_departure`. Identity: `arrival − requested = duration + delay` (within timestep tolerance). | Mechanism / queue proxy |
| **Sequential fixed-pair worst** | `max(seq_primary, seq_secondary)` at k=2 from causal replay | Legacy Gate C (unchanged FAIL); not interchangeable with 36-probe microscopic median |
| **Equal-destination-weight MAE** | Mean absolute in-motion error averaged within destination, then equal weight across destinations | Stage 5 mitigation/diagnosis screens |

## Physical endpoint convention (fresh Stage 5 cohort)

- **Origin:** passenger destination edge; SUMO `departPos=0`; **origin edge included** in route.
- **Arrival:** end-of-site-edge proxy (not charger-door access); logged positions and hashes.
- **Estimates:** all causal/retrospective field sums include **initial origin-edge travel** under the same convention; `origin==site` handled without double count.

## Execution vs assignment

- **Assignment key:** `(case_id, policy, k, site_id, role)`.
- **Execution key:** `(scenario, seed, requested_dep, origin/arrival edge+pos, profile, path_hash, experiment_version)`.
- Simulate once per execution key; join outcomes to **all** assignments; `audit_cardinality` required.

## Estimators (F0–F6)

| ID | Label | Causal at t0? | Notes |
|----|-------|----------------|-------|
| F0 | Free-flow same geometry | Yes | Weak reference, not strong static comparator |
| F1 | Causal edgeData snapshot (age ≤300 s) | Yes | Legacy aggregate field |
| F2 | Retrospective sequential entry-time replay | No | Support/censoring explicit |
| F3 | Retrospective speed-integrated replay | No | Labeled approximation |
| F4 | Completed background traversal median blend | Yes | `w=n/(n+3)`; n=0 → F0 flagged |
| F5 | Historical training-seed bin means | Yes (frozen field) | Strong static baseline; not observed Casablanca traffic |
| F6 | Reliability-weighted `w·obs + (1−w)·F5` | Yes | λ, θ frozen from calibration only |

Scoring uses **identical planned routes**; F2/F3 reported separately from causal F0/F1/F4/F5/F6.

## Policies (controls)

| Policy | Role |
|--------|------|
| B1 | Free-flow paths/sites |
| B2 | Causal snapshot ranking of B1 sites/paths |
| B3 | Causal snapshot paths and sites |
| BH | Historical-only (F5) route/site selection — fresh vs typical congestion test |
| BR | F6 reliability-weighted selection (frozen 36-case subset minimum) |
| DART | Historical negative comparator (no optimization) |

## Denominators and failure handling

- **Planned assignments:** all role rows in frozen case table (e.g. 216×8 = 1728 pre-dedupe primary).
- **Valid microscopic pair:** both policies, both roles finite, route verified, **no unaccounted teleport**, endpoints match freeze.
- **Unknown/censored:** count explicitly; deadline failure only if known lower bound exceeds D; teleports/telemetry gaps → **unknown**, not success.
- **Gate summaries:** read thresholds from frozen config; no hardcoded post-outcome changes.

## Gates (legacy vs Stage 5)

| Gate | Cohort | Stage 5 treatment |
|------|--------|-------------------|
| G4/G6/D (Stage 2–3 energy/DART) | Historical | **Unchanged FAIL** — not reopened |
| V | Path witnesses | Independent reload + hash/time |
| P | Regime spread T_k | Descriptive |
| C | B1 vs B3 sequential fixed-pair | **FAIL preserved**; holdout unseal **blocked** |
| M | Matched probe benefit | Superseded microscopic audit (−1 s / −6.5 s medians on rejoined panel) |
| H | Holdout | **LOCKED** after C fail |
| Integrity (Stage 5) | Fresh test | ≥90% valid paired primary; no systematic endpoint/teleport defects |

## Sign conventions

Paired contrasts: **baseline − comparator** (positive ⇒ comparator faster/shorter). B3 vs BH and BR vs BH use **request-to-arrival** on common valid cases for operational claims; estimator MAE uses **in-motion duration**.

## Seeds and leakage

- Training `20261211/20261212`; calibration `20261213`; test `20261201/20261202` (replace if exposed).
- F5 fit on training only; F6 λ,θ on calibration only; test outcomes never tune estimators or routes.

## Valid trip record

Finite arrival and duration; verified route hash; matching config/seed; intended site; teleport evidence present and zero for probes; `classify_probe_completion` passes.