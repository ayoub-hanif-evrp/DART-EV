# Stage 5.1 progress

| Checkpoint | Status | Evidence or dependency |
|---|---|---|
| Baseline and pre-outcome validation plan | FROZEN | `BASELINE_AND_REVIEW_RESPONSE.md`, `PROTOCOL.md`, `configs/stage5_1.yaml` |
| P0 scientific integrity | PASS_INTEGRITY | `INTEGRITY_CORRECTIONS.md`, `results/stage5_1/p0_integrity.json`, `results/stage5_1/audit/` |
| P1 SUMO integration | PASS_INTEGRITY | `INTEGRATION_AUDIT.md`, `results/stage5_1/integration_p1-02/`. From-zero TraCI replay is the verified architecture for this checkpoint. |
| P2 design freeze through P6 manuscript | NOT_RUN | Independent scientific review and explicit authorization required |

The reviewed baseline is commit `34c67b97f97da358e3647eb1d1b785a2c9a837a7`. Use the dedicated `stage5-1-integrity-final` branch. Record execution attempts, evidence locations, any deviations and safe resume points here. Keep results under `results/stage5_1/`. The pre-existing untracked historical runs and helper scripts are outside the checkpoint commits.

## Execution log

- `c6990f6` froze the baseline and validation plan. `157b21a` committed P0 audit evidence and corrections.
- `fixture-dev-01` identified SUMO's `vaporized="end"` at the observation horizon. A censored status now requires the matching no-arrival event stream and vehicle occupancy or pending-state evidence.
- `p1-01` exposed TraCI's required arrival-position token `max` for end-of-edge probes. The original attempt is retained. `p1-02` uses that token, with the original endpoint and all acceptance tolerances. Ten-second edge bins on the toy fixture resolve its 40-second causal cutoff. The real panel keeps the frozen 60-second bins.
- `p1-02` initially flagged an incorrect case join mixing recurring Rush Hour with its restricted counterpart. The failed postprocessing records are retained. Exact planned case IDs resolve the mismatch. Production and independent raw audits passed using the same 43 SUMO process records.
- Stop at P1. The branch and compact audits are ready for independent scientific review. The main open questions for that review are post-insertion background divergence, sparse intervention-edge support, and the design/runtime cost of from-zero branching.
