# DART-EV final-fix progress ledger

Authoritative plan: `prompts/DART_EV_FINAL_CONSOLIDATION.md`.  
Environment: Windows, Python 3.12.10 + local uv Python 3.11.15.

| Gate | Status | Notes |
| --- | --- | --- |
| Consolidation Package 1 | PASS (local) | Maintained-demand comparator; design-level stats; py3.11 reproduce fixed |
| Consolidation Package 2 | PASS (local) | RESULTS/T03/F05 updated; visual review recorded |
| Consolidation Package 3 archive+remove | PASS (local) | Obsolete review ledgers + one-shot scripts archived then deleted |
| Consolidation Package 3 verification | IN PROGRESS | build/reproduce/verify/pytest then push/CI |
| Public CI 4/4 | PENDING | after authorized push |

## Headline scientific state

- Primary lifecycle comparator design median **0.955** (6/16); run **0.978** (23/48)
- Verdict `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`
- Compression S=100 k=2 **0.788**; sparse long repair **≈5.06×**
- Manuscript untouched

## Cleanup archive

- ZIP SHA-256 `b8e91ce4da30274f5ced1bdddaaa1737d23771a56bef020a7f99a71097db014b`
- Receipt: `docs/package3_cleanup_receipt.md`, `results/verification/archives.json`
