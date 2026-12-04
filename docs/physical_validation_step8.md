# Step 8 physical validation protocol

Frozen machine-readable plan: `configs/physical_validation_step8.yaml` and lock `configs/physical_validation_step8.lock.json`.

## Scientific questions (kept distinct)

1. **Selected-witness timely prediction** (`rank1`) — first-site index witness under the indexed horizon; predicted timely by construction of that horizon.
2. **Second-site alternative from the same initial state** (`rank2`) — not a sequential trip from rank 1; station IDs must be distinct. Also the exogenous first-site-removed / remaining-site arm (modeled eligibility, not measured outages).
3. **Selected-path fixed-route deadline stress** (`rank1_deadline`) — same sealed rank-1 route and SOC; deadline set around predicted arrival before outcomes; may arrive late.

Operational charging status remains unobserved. Existing 144-route and 32-probe deposits are untouched.

## Panel

- 6 paired demand seeds `290001…290011` (odd), disjoint from fit/tune/holdout/release/diagnostic/fair-benchmark seeds.
- Arms: recurring `R` and corridor restriction (`U1`/`U2` as in the release control planner).
- 3 scopes × 6 draws × 2 arms = **36 planned probes** (+ 12 matched controls).
- SOC stress: ±80 Wh around the sealed threshold (reserve floor). Deadline offsets: ±12 s.
- Fit/motion model: archived corrected fit (`tmp/final-release/fitted.json`); not refit on Step 8 seeds.

## Reserve buffer

**Deferred.** No separate development-only buffer calibration is sealed for this panel; the fresh test set is not used to tune a buffer. The historical two false-feasible outcomes remain visible.

## Commands

```text
python -m dart_ev.realism.physical_validation_step8 preflight
python -m dart_ev.realism.physical_validation_step8 freeze
python -m dart_ev.realism.physical_validation_step8 seal
python -m dart_ev.realism.physical_validation_step8 run
python -m dart_ev.realism.physical_validation_step8 analyze
```
