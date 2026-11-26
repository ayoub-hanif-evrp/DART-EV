# Stage 3 Protocol (frozen before comparative outcomes)

**Frozen UTC:** 2026-11-26T23:35:00Z  
**Config:** `configs/stage3.yaml`  
**Starting commit:** `14be13d144d7988548b732e58010c95b754ea3b8`  
**Stage 01/02 verdicts unchanged:** REVISE / REVISE-TIME-ACCESSIBILITY  

## Scope

Dynamic charging **accessibility** and value of traffic information under a fixed continuation energy budget. Not a continuation of Stage 1 energy-routing superiority (G6 remains FAIL). Not DUE/SO DTA.

## Primary cohort

- 45 unique development destination edges from Stage 2  
- Regimes: normal, rush_hour, night  
- Departures: 900, 1500, 2100 s  
- Primary: Dacia Type2-conservative, 3-site partial inventory, b=5%, continuation SOC=30%, k=1/2  
- Energy: α=0.117249 kWh/km, P_aux=0 (conditional)  
- Causal age cap: 300 s  
- Primary deadline: 15 min (also report 5/10/20/30)  

## Policies (frozen)

B0 distance proxy; B1 free-flow exact; B2 causal times on B1 paths; B3 causal exact RCSP; DART upper-quartile of ≤3 completed snapshots; H bounded hindsight over union.

## Gates A–D

Frozen in `configs/stage3.yaml`. Old G4/G6 remain FAIL. Holdouts locked.
