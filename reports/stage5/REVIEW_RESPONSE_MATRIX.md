# External review / audit response matrix (Stage 05 V2)

| Reviewer / audit point | Implementation | Evidence | Status |
|------------------------|----------------|----------|--------|
| Gate C 314/405, +75.5 s, 237/10/67 | Independent historical join | `results/stage5/historical_audit/` | Done |
| Probe join by path_hash not policy | `historical_audit.py` | corrected median −1 s / −6.5 s | Done |
| Shared-route assignment loss in Stage4 | `assignment_map.py` many-to-one | cardinality JSON per phase | Done |
| Endpoint mismatch origin/SUMO | `endpoints.py` include origin edge | stage5.yaml endpoint_convention | Done |
| Horizon metadata vs sparse bins | `horizon.py` persist empty bins | horizon_parse.json per sim | Done |
| Teleport blind spot | `teleport_audit.py`; vaporized; summary teleports | probe invalidation rules | Done |
| Holdout unseal when C failed | `holdout_guard.py` + freeze.unseal | locked | Done |
| Extreme panel not representative | diagnostic only; critical SOC separate | CRITICAL_SOC report | Done |
| Non-independence of cases | destination-cluster bootstrap | gates_v5 | In progress with primary |
| Weak free-flow baseline | F5 historical baseline mandatory | F5 field + BH policy | Done |
| Uncertain charger snaps | snap sensitivity panel | `snap_sensitivity_*.csv` | Done |
| Seeds as demand days | explicit replication note | stage5.yaml / freeze | Done |
| Literature leads | verified titles/DOIs | LITERATURE_POSITIONING_V5.md | Done |
| DTA 2027 dates | rechecked site | 15 Jan vs 31 Jan discrepancy noted in literature report | Done |
| Aggregate vs micro validation gap | RQ1–RQ3 measurement design | campaign primary/spatial | Running |
