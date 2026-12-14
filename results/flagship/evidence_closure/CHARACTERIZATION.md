# Effective revision characterization

| Trace stratum (median over 6) | Distinct scenarios | Distinct graphs | No-ops |
|---|---:|---:|---:|
| repeating_local | 2 | 1 | 100 |
| nonrepeating_local | 40 | 1–14 | 56–100 |
| mixed_local_broad | 3 | 3 | 50 |
| short_reopen_noop | 3 | 1 | 20 |
| origin_sensitivity | 2 | 1–2 | 0–50 |

Per-trace detail: `characterization/*.json`.

## Interpretation

**Repeating / short parity with rebuild.**  
Under the tested origins and corridors, alternating restriction/clear often induces **no effective arc/terminal/state change** in the reachable graph (all 100 repeating revisions classified no-op; a single semantic graph digest). Lifecycle cost is then dominated by cold construction and queries, so incremental repair cannot beat rebuild.

**Non-repeating local.**  
Forty distinct scenario keys per 100-revision trace; graph digests range from 1 to 14 depending on whether progressive windows actually rewire reachable samples. When graphs diversify, rebuild and snapshot miss costs rise; the index’s confirmed advantage vs rebuild/selective concentrates here. Scenario diversity ≠ graph diversity: many forecast edits are no-ops at the movement-graph level.

**Mixed.**  
Three recurring scenarios/graphs (local, clear, rush). Snapshot reuse explains the snapshot win; half of revisions are no-ops.

**Do not equate forecast changes with effective graph edits.**
