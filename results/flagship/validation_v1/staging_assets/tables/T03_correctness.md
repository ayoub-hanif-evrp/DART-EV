| Check | Reference independence | Tested scope | Unit | Expected | Observed | Mismatches | Unresolved | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Historical endpoints | cross-method vs rebuild | 300 rows | row | 300 | 300 | 0 | 0 | PASS |
| Historical phase digests | positional SHA-256 | 5 methods x 2250 | phase | 2250 | 2250 | 0 | 0 | PASS |
| Independent forward tiny DAG | forward samples; no Inverse/Index | 100 randomized instances plus fixtures | instance | 100 | 100 | 0 | 0 | PASS |
| Witness replay tiny fixture | forward sample replay | fixture after edit | witness | 1 | 1 | 0 | 0 | PASS |
| Outage enumeration | subset max vs rank k+f | one 4-site inventory | deletion family | 1 | 1 | 0 | 0 | PASS |
| Prospective phase agreement | cross-method digests | run_validation_v1_fair | trace-repeat | 85 | 85 | 0 | 0 | PASS |
| Real-network forward and witness | ForwardModel plus witness replay | 3 traces, selected phases, 4 origins | origin-phase | 48 | 48 | 0 | 48 | PASS_FORWARD_WITNESS |
| Independent enumeration on real graphs | exhaustive forward SOC sweep | same subset | origin-phase | 48 | 0 | 0 | 48 | UNRESOLVED_GRAPH_SIZE |
