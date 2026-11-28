# Stage 5.1 progress

| Checkpoint | Status | Evidence or dependency |
|---|---|---|
| Baseline and pre-outcome validation plan | FROZEN | `BASELINE_AND_REVIEW_RESPONSE.md`, `PROTOCOL.md`, `configs/stage5_1.yaml` |
| P0 scientific integrity | PASS_INTEGRITY | `INTEGRITY_CORRECTIONS.md`, `results/stage5_1/p0_integrity.json`, `results/stage5_1/audit/` |
| P1 SUMO integration | PASS_INTEGRITY | `INTEGRATION_AUDIT.md`, `results/stage5_1/integration_p1-02/`. From-zero TraCI replay is the verified architecture for this checkpoint. |
| P2 design freeze | FROZEN_AWAITING_P3_APPROVAL | `P2_PILOT_PROTOCOL.md`, `P2_DESIGN_EVIDENCE.md`, `results/stage5_1/p2/freeze.json` |
| P3 pilot through P6 manuscript | NOT_RUN | Independent P2 review and explicit researcher authorization required |

The reviewed baseline is commit `34c67b97f97da358e3647eb1d1b785a2c9a837a7`. P0 and P1 were developed on `stage5-1-integrity-final` and consolidated into `main` at the researcher's request. Use `main` for the P2 checkpoint to preserve the one-branch GitHub setup. Historical raw results and untracked helper scripts stay outside the P2 commits.

## Execution log

- `c6990f6` froze the baseline and validation plan. `157b21a` committed P0 audit evidence and corrections.
- `fixture-dev-01` identified SUMO's `vaporized="end"` at the observation horizon. A censored status now requires the matching no-arrival event stream and vehicle occupancy or pending-state evidence.
- `p1-01` exposed TraCI's required arrival-position token `max` for end-of-edge probes. The original attempt is retained. `p1-02` uses that token, with the original endpoint and all acceptance tolerances. Ten-second edge bins on the toy fixture resolve its 40-second causal cutoff. The real panel keeps the frozen 60-second bins.
- `p1-02` initially flagged an incorrect case join mixing recurring Rush Hour with its restricted counterpart. The failed postprocessing records are retained. Exact planned case IDs resolve the mismatch. Production and independent raw audits passed using the same 43 SUMO process records.
- Stop at P1. The branch and compact audits are ready for independent scientific review. The main open questions for that review are post-insertion background divergence, sparse intervention-edge support, and the design/runtime cost of from-zero branching.
- The independent reviewer accepted `dc9715d` within its demonstrated scope and the researcher authorized P2. P2 used eight recurring, no-probe training runs and recorded an initial and amended disruption screen. The final design specifies 28 routes, five origins, ten proposed evaluation draws and a three-draw pilot. A portable archive supports independent replay of representative P1 raw observations and recomputation of all eight P2 traffic windows.
- `daebc2f` records the P2 selection code, training evidence, static route witnesses and archive index. The P2 freeze binds 19 text artifacts. The archive verifier checked 199 indexed files and reproduced all eight training windows and the representative failed restore. The suite returned 93 passed and one opt-in long simulator test skipped. Focused lint checks passed.
- Stop at P2 for review. The next decision concerns the specified P3 pilot. The proposed disruption has training support and static geometry evidence. Its realized severity, signal in route choices, and attainable precision remain pilot questions. P2 generated no pilot or test demand, probe outcomes or predictions.
