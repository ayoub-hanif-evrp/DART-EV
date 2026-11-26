# Model Contract V2 (Stage 2)

## Units

| Quantity | Unit |
|----------|------|
| Distance | m (graph), km (energy) |
| Time | seconds |
| Energy | kWh |
| Power (aux) | kW |
| SOC | fraction of usable capacity |
| Safety margin b | fraction of usable capacity |

## Mathematics (nonnegative pilot)

```
E(P) = Σ_e [ α · dist_km(e) + P_aux · tt_hours(e) ]
A_k(v,t) = k-th smallest continuation energy to distinct compatible sites
R_k = b · Cap + A_k
Q_k(P) = (E(P) + R_k) / Cap
```

Continuation scoring excludes re-charging the destination edge already traversed.

## Causal vs realized

- **Causal / snapshot:** `ForecastSnapshot` at decision `as_of=depart_t`. Only intervals with `end ≤ as_of`. Persistence forecast. No along-route information advance. Label: `snapshot_routing_not_exact_tdsp` (FIFO not assumed).
- **Realized:** interval containing edge entry time (`begin ≤ t < end`). Missing → last completed with `end ≤ t` (imputed) then free-flow (imputed). No nearest-future fill.
- **Free-flow S:** static free-flow times for selection geometry; fair comparison evaluates the same route under realized costs separately.

## Energy confounder

Primary Stage 2 surrogate freezes Stage 01 fit α≈0.117249 kWh/km, **P_aux=0**. On fixed geometry, predicted energy is independent of congestion. Aux sensitivities (0.3/0.8/1.5 kW) are engineering assumptions for diagnostics only — not used to pass gates.

## Inventory

Documented **partial** public inventory (`stage2_partial_v1`). Dacia Type2-conservative filter excludes CCS/CHAdeMO-only Tafraouti (3 primary sites). Not a complete Casablanca census.

## Limitations

Edge-level costs (no turn delay); sparse edgeData imputation; bounded candidate pool; Nominatim coordinate uncertainty 40–200 m; no live charger status; single-vehicle probes; not DUE/SO DTA.
