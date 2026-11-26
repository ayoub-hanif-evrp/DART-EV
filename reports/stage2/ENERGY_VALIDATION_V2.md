# Energy Validation V2

## Primary surrogate (frozen before Stage 2 outcomes)

| Parameter | Value | Source |
|-----------|-------|--------|
| α | 0.117249 kWh/km | Stage 01 nonnegative clip fit |
| P_aux | **0.0 kW** | Regen-dominated unconstrained fit → clipped |
| Holdout MAE (Stage 01) | 0.130 kWh | `results/stage1/energy/validation.json` |

**Critical confounder:** with P_aux=0, fixed-route surrogate energy is independent of travel time/congestion.

## Aux sensitivity (engineering assumptions — not gate-tuned)

| Case | P_aux kW | MAE on 24 probes | Notes |
|------|----------|------------------|-------|
| primary | 0.0 | 0.106 | Frozen |
| low | 0.3 | 0.121 | Assumption |
| mid | 0.8 | 0.156 | Assumption |
| high | 1.5 | 0.215 | Assumption |

Increasing aux **worsens** MAE vs SUMO probes; not used to manufacture a G4 pass.

## Cross-regime paired geometries

Stage 01 probe panel (24 trips) does **not** contain identical OD geometries repeated across normal/rush/night (0 matched cross-regime geoms). Therefore probe-based between-regime energy Δ cannot be estimated from that panel alone. Pilot outcomes under P_aux=0 will show near-zero energy regime differences by construction.

## SUMO model notes

- SUMO 1.28.0; emissionClass `Energy/unknown` with battery device params.
- Battery traces parsed Wh→kWh; regeneration can yield low net energy.
- Primary settings frozen; no parameter search against gates.

Machine-readable: `results/stage2/energy/validation_v2.json`.
