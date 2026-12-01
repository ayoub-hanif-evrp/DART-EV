# Implementation status

| Gate | Status | Evidence |
|---|---|---|
| G0 | Verified archival tag, 12 legacy ZIPs and explicit retirement ledger. | archive/pre-incremental-routing, legacy_archive.md |
| G1 | Reviewed closest methods and recent work. Two full papers were unavailable. Limited engineering claim documented. | literature_and_novelty.md |
| G2 | Inverse, compression and repair proved with non-strict tie semantics. | theory.md |
| G3 | Exactness verified against direct and independent forward references. | results/final/verification/model_exactness.json |
| G4 | API, CLI, serialization guard and CI tested locally. Clean-checkout smoke checks pending. | src/dart_ev/incremental, examples |
| G5 | Frozen design executed. All 88 jobs completed, 594 matched phase checks agreed. | protocol.md, results/final/benchmark_timings.json |
| G6 | Completed 12 controls and 18 of 32 prespecified physical slots. Fourteen no-route slots remain in the denominator. | results/final/application_plan.json, application_raw_audit.json |
| G7 | Retired legacy files after verified backup. Twelve retained tests pass locally. | repository_inventory.md, legacy_archive.md |
| G8 | Independent raw and compact audits complete. Figures and tables generated. Clean-checkout reproduction pending. | results/final |
| G9 | DTA 2027 draft compiled. Final completion report pending clean-checkout reproduction. | paper/MANUSCRIPT.tex |

Baseline commit 25cd85d73e8f843fd2887e3c2bb9d5188ce9ca04, tree 7b07fde9b09c82e31f655bc15f49e8145ea76d14. The active branch is dart-ev-incremental-routing. Local archives reside in %LOCALAPPDATA%/DART-EV-archives/pre-incremental-25cd85d. The authoritative implementation prompt is retained under prompts.
