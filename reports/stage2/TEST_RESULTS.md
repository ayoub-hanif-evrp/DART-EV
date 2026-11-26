# Stage 2 Test Results

**Command:** `python -m pytest tests -q --tb=line`  
**Result:** all collected tests passed; 1 integration test skipped without `RUN_SUMO_SIM=1`.

Stage 2 additions: `tests/test_traffic_costs_v2.py`, `tests/test_stage2_corrections.py`; updated causal semantics in `tests/test_traffic_costs.py`, `tests/test_feasibility.py`.

Independent replay (key-join, budget sample): `results/stage2/independent_replay.json` — **600/600 match**.
