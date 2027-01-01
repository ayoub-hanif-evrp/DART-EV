# Vehicle specification source notes

**Frozen:** 2026-11-25

The experiments use representative electric-passenger profiles for the Dacia Spring and Renault Megane E-Tech family. Values support feasibility arithmetic, including usable capacity and connector eligibility. They are not homologation or marketing claims.

## Dacia Spring (`dacia_spring_representative`)

| Field | Value in profile | Caveat |
| --- | --- | --- |
| Usable capacity | 26.8 kWh | Manufacturer materials often cite gross capacity near 27.4 kWh; usable capacity depends on trim and battery management |
| Gross capacity | 27.4 kWh | Recorded for reference; routing uses usable capacity only |
| Mass | 1015 kg | Catalog mass may differ by market and trim |
| Connectors | Type 2 AC; CCS DC optional | Many Spring trims are AC-only; DC fast charge is not assumed unless the profile explicitly allows CCS |
| Source URL | https://www.dacia.ma/gamme-electrique-et-hybride/spring-city-car/compare-specifications.html | Moroccan market page |
| SUMO type | `electric_passenger_small` | Generic SUMO electric-vehicle template |

Usable versus gross: reserve and starting-charge calculations use usable capacity only.

CCS optional: if a run assumes a CCS-only site, a Type-2-only Spring configuration must be excluded in sensitivity analysis.

Energy-surrogate defaults of 0.14 kWh/km and 0.8 kW auxiliary power were placeholders until the probe fit overwrote them. The reported routing model uses the frozen simulation parameters in `experiment.yaml`.

## Renault Megane E-Tech (`megane_etech_representative`)

| Field | Value in profile | Caveat |
| --- | --- | --- |
| Usable capacity | 60.0 kWh | Profile sets usable equal to gross for simplicity |
| Gross capacity | 60.0 kWh | Not independently re-verified on 2026-11-25 |
| Mass | 1755 kg | Representative mid-size hatch |
| Connectors | Type 2 AC; CCS DC | Standard fast-charge expectation for long legs |
| Source URL | https://www.renault.ma/e-tech-electric/recharge.html | Manufacturer charging overview |
| SUMO type | `electric_passenger_medium` | Generic template |

Energy-surrogate defaults of 0.17 kWh/km and 1.0 kW auxiliary power are a higher mass and auxiliary prior than the Spring profile.

## Separation of sources

1. Manufacturer-facing fields, including capacity and connectors as stated on the cited pages, may still change if those pages change.
2. Simulation assumptions, including consumption and auxiliary power, were taken from the frozen experimental configuration rather than from brochures.
3. These notes carry no warranty on the specifications.

The reported Casablanca model uses the usable capacity and simulation parameters recorded in `experiment.yaml`.
