# PILOT_PROTOCOL (frozen)

**Frozen UTC:** 2026-11-25T18:34:10+00:00 (see `results/stage1/pilot_freeze.json`)

**Config path:** `configs/stage1.yaml`  
**Config SHA256:** `0079892017ce8e1bc6ac2502dc8dcd764eaf04c48674284871d1f713ccdac596`  
**Stable content hash (`config_hash`):** `5f96bf458a4e43ae58f7e722946531fc4de09df18918fd9fc8af5d0d4212eec0`

---

## Predeclared design

| Parameter | Value |
|-----------|--------|
| Seed | **20261125** (`seed_label`: `20261125`) |
| Departures (s within scenario hour) | **900, 1500, 2100** |
| Development scenarios | `normal`, `rush_hour`, `night` |
| Holdout scenarios | `friday_prayer`, `ramadan_iftar` |
| Safety margin **b** | **5%** of usable capacity (`primary_b_fraction: 0.05`) |
| SOC grid (%) | 5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100 |
| Operational SOC band (routing trims) | 15%–80% |
| Redundancy **k** | **1, 2** |
| Candidate cap | **6** |
| Policies | **S, T, E, F, H** |
| Target / minimum OD pairs | 100 / 60 |
| Holdout fraction | 0.20 (`holdout_hash_prefix`: `holdout_v1`) |

**Simulation bins:** primary 60 s; sensitivity 300 s (sensitivity analyses only if invoked).  
**SUMO step length:** 1 s. Warmup: 0 s. Drainage: `no_new_demand_after_official_hour`.

---

## Policy definitions (frozen semantics)

See `reports/MODEL_CONTRACT.md` for causal vs hindsight. Summary:

- **S:** free-flow fastest path.
- **T:** causal fastest path at departure snapshot.
- **E:** causal minimum energy proxy path.
- **F:** best causal **predicted** travel time among paths with feasible prefix + k-site witness.
- **H:** same selection rule as F under **retrospective** travel times (evaluation only).

---

## Sampling and holdouts

OD pairs are drawn deterministically from seed `20261125` with hashed holdout assignment (`holdout_v1` prefix). Holdout scenarios must **not** be used to tune energy/routing parameters before the frozen report.

**Pre-freeze sample artifact:** `results/stage1/pilot_od_sample.json` (+ `.csv`).

---

## Gates (G1–G6)

Thresholds are in `configs/stage1.yaml` under `gates:`. Outcomes are computed only from:

- `results/stage1/pilot_outcomes.parquet` (or `.csv`) when `dart_ev.cli pilot run` completes
- `results/stage1/pilot_replay.json`
- `reports/DATA_AUDIT.json`, energy validation, site inventory

**Outcome table (fill by report generator — not pre-committed here):**

| Gate | Criterion (abbrev.) | Pass? | Numerator / denominator | Evidence path |
|------|---------------------|-------|---------------------------|---------------|
| G1 | Data + scenarios | _pending_ | _pending_ | `reports/DATA_AUDIT.json` |
| G2 | ≥3 sites, continuation coverage | _pending_ | _pending_ | `sites_primary_snapped.csv` |
| G3 | Sample + energy validation | _pending_ | _pending_ | `pilot_od_sample.json`, energy/ |
| G4 | Traffic sensitivity | _pending_ | _pending_ | pilot outcomes |
| G5 | A₂−A₁ spatial signal | _pending_ | _pending_ | pilot outcomes |
| G6 | Policy F vs T headroom | _pending_ | _pending_ | pilot outcomes |

---

## Amendment log

| UTC | Change | Rationale | Affects outcomes? |
|-----|--------|-----------|-----------------|
| _(none at freeze)_ | Protocol frozen at first `pilot freeze` without post-outcome edits | — | — |
| 2026-11-25T19:45:00Z | **Computational bound (pre-outcome):** evaluate **primary profile on all development ODs**; evaluate **secondary profile on the first 20 development ODs** sorted by `od_id` only. Sparse edgeData bin cache (observed edges only). | Full dual-profile × 84 OD × 3 scenarios × 3 departures × 5 policies × 2 k exceeded practical wall-clock on 353 MB edgeData loads; bound declared **before** inspecting comparative opportunity outcomes. Primary profile remains the G6 decision profile. | Narrows secondary-profile denominators only; primary gates unchanged in design. |
| 2026-11-25T20:10:00Z | **Computational bound (pre-outcome, supersedes secondary subset):** Stage 1 opportunity gates use **primary profile only** (`dacia_spring_representative`) on all development ODs. Secondary profile deferred to Stage 2 sensitivity. Continuation energies cached by (dest, site, 60 s arrival bin). | Measured ~3 min/OD with dual profile; primary-only keeps G1–G6 denominators intact for the declared primary EV. Declared before inspecting opportunity outcomes. | Secondary-profile rows absent; G6 still primary-profile as specified. |

Amendments must be recorded with rationale and timestamp **before** inspecting affected outcomes. Any change to hashed config requires a new `pilot_freeze.json` and a new row above.

---

## Execution status (2026-11-25)

| Step | Artifact | Status |
|------|-----------|--------|
| Config freeze | `results/stage1/pilot_freeze.json` | **Present** |
| OD sample | `results/stage1/pilot_od_sample.json` | **Present** |
| Pilot outcomes | `results/stage1/pilot_outcomes.*` | **Not present** at protocol write—run `python -m dart_ev.cli pilot run` |
| Gate report | `reports/PILOT_GATES.md` (generator) | **Not present** until outcomes exist |

No gate pass/fail numbers are asserted in this document until artifacts exist.

---

## Related documents

- `reports/MODEL_CONTRACT.md` — mathematics and limitations
- `reports/DATA_PROVENANCE.md` — network and data hashes
- `reports/CHARGING_INVENTORY_AUDIT.md` — site primary set