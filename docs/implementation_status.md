# Implementation status

| Gate | Status | Evidence |
|---|---|---|
| G0 | Archive tag verified. Local readback in progress. | archive/pre-incremental-routing |
| G1 | Focused search and primary-source comparison in progress. | Literature review to be committed |
| G2 | Proofs written. | theory.md |
| G3 | Exactness checks passed against both references. | tests/test_incremental.py |
| G4 | CLI and CI implemented. Clean install verification pending. | src/dart_ev/incremental |
| G5 | Protocol frozen before campaign. Sizing preflight completed. | protocol.md and configs/experiment.lock.json |
| G6 | Legal geometry preflight completed. Run sealed replay panel next. | protocol.md and model_contract.md |
| G7 | Awaiting verified backup before legacy cleanup. | scripts/archive_legacy.py |
| G8 | Pending experimental outputs. | results/final |
| G9 | Pending final evidence and verdict. | DTA 2027 short-paper draft |

Baseline commit 25cd85d73e8f843fd2887e3c2bb9d5188ce9ca04, tree 7b07fde9b09c82e31f655bc15f49e8145ea76d14. The active branch is dart-ev-incremental-routing. Local archives are adjacent to the repository under archive/DART-EV-pre-incremental-25cd85d. The authoritative implementation prompt is retained under prompts.
