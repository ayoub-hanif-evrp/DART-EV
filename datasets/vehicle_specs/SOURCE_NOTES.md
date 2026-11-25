# Vehicle specification source notes

**Frozen:** 2026-11-25  
**Profiles:** `datasets/vehicle_specs/profiles.yaml`, `profiles.csv`

Stage 1 uses **representative** electric-passenger profiles for the Dacia Spring and Renault Megane E-Tech family. Values support **feasibility arithmetic** (usable kWh, connector eligibility), not homologation or marketing claims.

---

## Dacia Spring (`dacia_spring_representative`)

| Field | Value in profile | Caveat |
|-------|------------------|--------|
| Usable capacity | 26.8 kWh | Manufacturer materials often cite **gross** ~27.4 kWh; **usable** fraction is trim- and BMS-dependent |
| Gross capacity | 27.4 kWh | Recorded for audit; routing uses **usable** only |
| Mass | 1015 kg | Check trim; Moroccan catalog may differ from EU spec sheets |
| Connectors | Type 2 AC; **CCS DC optional** | Many Spring trims are AC-only; **DC fast charge not assumed** unless profile explicitly allows CCS |
| Source URL | https://www.dacia.ma/gamme-electrique-et-hybride/spring-city-car/compare-specifications.html | Moroccan market page; re-verify before publication |
| SUMO type | `electric_passenger_small` | Generic SUMO e-vehicle template |

**Usable vs gross:** Pilot reserve and Q_k use **usable_capacity_kwh** only. If usable is overstated, feasibility is **optimistic**.

**CCS optional:** If a run assumes CCS-only site (e.g. Tafraouti without Type 2 in directory), a Type-2-only Spring configuration must be excluded in sensitivity—see charging audit.

**Energy surrogate defaults:** α = 0.14 kWh/km, P_aux = 0.8 kW — placeholders until probe fit overwrites `results/stage1/energy/`.

---

## Renault Megane E-Tech (`megane_etech_representative`)

| Field | Value in profile | Caveat |
|-------|------------------|--------|
| Usable capacity | 60.0 kWh | Profile sets usable = gross for simplicity |
| Gross capacity | 60.0 kWh | **Not independently re-verified** on 2026-11-25 |
| Mass | 1755 kg | Representative mid-size hatch |
| Connectors | Type 2 AC; **CCS DC** | Standard fast-charge expectation for long legs |
| Source URL | https://www.renault.ma/e-tech-electric/recharge.html | Manufacturer charging overview, not a full spec PDF |
| SUMO type | `electric_passenger_medium` | Generic template |

**Usable vs gross:** Renault often reports WLTP range tied to usable energy; treat 60.0 kWh as **working representative** subject to probe validation.

**Energy surrogate defaults:** α = 0.17 kWh/km, P_aux = 1.0 kW — higher mass/auxiliary prior than Spring.

---

## Separation of concerns

1. **Verified-by-OEM fields** (capacity, connectors as stated on cited pages) — may still be wrong if pages change.
2. **Simulation assumptions** (α, P_aux, SUMO `vType`) — fit from SUMO battery probes, not from brochures.
3. **Legal/compliance** — this repository is a research prototype; no warranty on specifications.

---

## Update procedure

1. Edit `profiles.yaml` with `source_date` and `notes`.
2. Re-run `python -m dart_ev.cli data audit` if manifests reference vehicle profiles.
3. Re-freeze pilot only if capacity changes affect protocol (`PILOT_PROTOCOL.md` amendment).