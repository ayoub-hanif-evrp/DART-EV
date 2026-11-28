# PROMPT 05 HANDOFF — DART-EV final stage (V2)

**Starting / reviewed remote HEAD:** `51438b4eacb1f6b1c1e6b8ee54369a1d74e557c8`  
**Final recommendation:** `DESCRIPTIVE-ONLY`  
**Do not start Stage 06.**

## Completed

| Item | Location / note |
|------|-----------------|
| Historical audit reproduction | `reports/stage5/RESEARCHER_AUDIT_REPRODUCTION.md`, `results/stage5/historical_audit/` |
| Protocol freeze + splits | `configs/stage5.yaml`, `results/stage5/freeze.json`, planned_cases_*.csv |
| Corrections (assign/endpoints/horizon/teleport/holdout) | `src/dart_ev/stage5/*`, `CORRECTION_AUDIT_V5.md` |
| F5 train (seeds 20261211/12) | `results/stage5/training/f5_field/` (JSON local; CSV+hash committed) |
| F6 calibrate/lock (λ=200, θ=60) | `results/stage5/calibration/f6_locked.json` |
| Interference → isolated probes | median \|Δ\|≈524 s; `diagnostic/interference/` |
| Primary 216 cases / 1800 roles / 1237 trips | `results/stage5/primary_test/` |
| Spatial 108 cases / 864 roles / 525 trips | `results/stage5/spatial_test/` |
| Critical SOC + snap sensitivity | `critical_soc*`, `snap_sensitivity*`, reports |
| Literature + paper draft | `LITERATURE_POSITIONING_V5.md`, `paper/` |
| Gates / claim matrix / repro | `FINAL_DECISION.json`, `CLAIM_EVIDENCE_MATRIX.md`, `REPRODUCIBILITY.md` |
| Unit tests | 23 passed (`test_stage5_*.py`) |

## Headline findings (denominators)

- Integrity: **100%** finite k=2 pairs (900/900; both seeds).
- F1 dest-balanced MAE: **361.6 s** (seed1 282 / seed2 438); bootstrap ~[344, 623] historically on prior run — see `gates_v5.json`.
- F5 MAE **56.8 s**; F6 **62.3 s**; F4 **140.6 s** (unique routes n=1237).
- Diagnosis: **FAIL** (deadline disagree 5.1% < 10% despite large MAE).
- Mitigation: **FAIL** (F4/F6 beat F1 not F5).
- Operational: **FAIL** (B3−BH median **−6 s**; BR−BH **0 s** on 36).
- Energy: SOC thresholds median ~0.37 > 30% continuation.

## Supported vs unsupported claims

**Supported:** corrected historical −1/−6.5 s medians; Gate C fail preserved; F5 dominates causal estimators; fresh info does not beat BH; energy non-binding under assumptions; isolated-probe necessity after interference.

**Unsupported:** VALIDATED-MEASUREMENT-CONTRIBUTION; mitigation success; operational ≥60 s benefit; batched-probe validity; citywide/field generalization.

## Blocked / limited

- Clean-clone full multi-hour SUMO regeneration not re-run in isolation at closeout (commands documented).
- Microscopic snap-sensitivity replay: modeled only (`not_run`).
- Raw edgedata/vehroute/probes_isolated retained locally; compact CSVs committed.
- Official DTA 2027 template still pending on site (reverify dates before submit).

## Reproduce

See `reports/stage5/REPRODUCIBILITY.md`. Critical: join tripinfo by `probe_id` via `parallel_probes.py`.

## Git

Push target: `https://github.com/ayoub-hanif-evrp/DART-EV.git` (`main`). Verify remote HEAD after push; report hash in agent final response (not self-referentially inside the same commit).

## Post-closeout fix

Committed `unconstrained_fastest_path` / `minimum_energy_path` in `src/dart_ev/accessibility/rcsp.py` so clean-clone imports of `stage5.critical_soc` and `stage5.snap_sensitivity` resolve (Prompt 05 §4.4 helpers accidentally left unstaged in the prior closeout commit).
