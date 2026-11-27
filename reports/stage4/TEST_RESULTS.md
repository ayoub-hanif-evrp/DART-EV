# Test Results Stage 4

```text
pytest tests -q
# ..........s........................................  (1 skipped SUMO-heavy integration)
```

Stage 4 correction tests (`tests/test_stage4_corrections.py`): sequential vs frozen; horizon censor; empty-hash fail; T1≠T2; fixed-pair max; enum path-cap → unresolved; speed-integrated vs sequential — **all pass**.

RCSP certification audit (324 queries on sensitivity destinations): 100% `unconstrained_time_feasible`. Clean-check: **ok**.
