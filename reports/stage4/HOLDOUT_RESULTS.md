# Holdout Results — LOCKED

Holdout policy outcomes were **not unsealed**.

## Reason

Corrected development Gate **C failed** (paired complete-case coverage 77.5% < 80% predeclared threshold). Per Stage 4 protocol: do not unlock holdouts to search for an alternate positive story after development decision-value failure.

## Technical preparation completed (no policy scoring)

- Overlap audit: 11/45 primary dest edges overlap holdout OD destinations; only **3** unseen holdout dest edges → `temporal_primary_spatial_limited`
- Drainage edgeData generated for `friday_prayer` and `ramadan_iftar` (horizon 7200 s) under `results/stage4/simulations/`
- Spatial cohort candidates recorded in `results/stage4/cohort_manifest.json`

## If later authorized

```powershell
python -m dart_ev.cli stage4 unseal-holdouts
python -m dart_ev.cli stage4 run --cohort temporal_holdout --force
python -m dart_ev.cli stage4 probes --panel temporal_holdout --force
```
