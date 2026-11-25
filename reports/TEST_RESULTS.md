# TEST_RESULTS — Stage 1

**Command:** `python -m pytest -m "not integration" --tb=line`  
**Result:** **23 passed**, 3 deselected (integration), ~0.72 s  
**Date:** 2026-11-25  

Integration tests (network SHA-256, SUMO binary) available with `-m integration` when `SUMO_HOME` is set; full five-scenario re-run gated by `RUN_SUMO_SIM=1`.

Corrections during Stage 1: battery Wh→kWh parser; `SumoXY` unpacking; snapped edge ID int→str; SUMO path resolution; `Energy/unknown` emission class; nonnegative α/P_aux fit; opportunity verdict requires joint G4–G6 for GO.
