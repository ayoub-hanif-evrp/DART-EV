# STEP 15B — Physical reliability experiment

**Status:** `BLOCKED` / **DEFERRED** (honest non-completion)

## Why blocked

Master prompt §15B requires **suitable independent data**: separate development-only residual calibration, frozen margin selection, and a held-out test set that is **not** the same panel used for tuning. Existing sealed deposits do **not** meet that bar.

| Asset | Role | Usable for 15B? |
|---|---|---|
| Package 3 (56 trips) | Historical SUMO feasibility / MedAE | Preserve as historical predictor-error evidence only |
| Step 8 (36 probes) | Historical both-rank / deadline stress | Preserve; **not** a calibration set |
| Independent sealed calib corpus for `r_eff` / reserve buffer | Required for 15B | **Absent** (locks explicitly defer) |

## Preserved historical evidence (not 15B)

- `results/source/package3_physical/` — 56/56 valid; near-reserve R2: 2 incorrectly feasible; deadline stress: 4 incorrectly infeasible; MedAE 23 s (R1) / 63 s (R2).
- `results/source/step8_physical/` — 36/36 valid; R2 false-feasible retained.
- Locks: `configs/physical_validation_package3.lock.json`, `configs/physical_validation_step8.lock.json` — reserve-buffer comparator deferred; no tune-on-holdout.

## Non-claims

- No per-driver operational safety guarantee.
- No field reliability claim from SUMO alone.
- No reserve-buffer or deadline-buffer recommendation without new sealed calibration + held-out evaluation.

## Acceptance mapping

Physical reliability work is **marked deferred/blocked** with preserved prior records — satisfies the STEP 15 gate’s “completed honestly or marked deferred/blocked” clause. STEP 15A remains `PASS`.
