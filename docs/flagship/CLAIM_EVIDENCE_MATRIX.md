# Flagship claim / evidence matrix

| Claim | Status | Evidence |
|---|---|---|
| Exact top-k thresholds + incremental repair (theory) | `SUPPORTED` | `docs/flagship/THEORY.md`, manuscript §§3–4, tests |
| Snapshot digest excludes revision; fair scenario identity under campaign assumptions | `SUPPORTED` | preflight + evidence_closure scenario audit |
| Phase 2 holdout correctness (cold/final) | `SUPPORTED` | confirmatory 300/300; 0 mismatches |
| Phase 2 per-revision threshold equality (all methods) | `SUPPORTED` | evidence_closure digests 30/30; oracle 4/4 |
| Non-repeating local advantage vs rebuild/selective/fastest | `SUPPORTED` | medians ≈2.293 / 1.831 / 1.595; wins 5/6 fastest, 6/6 selective |
| Large demand ratios are stratum-specific | `SUPPORTED` / not universal | repeating ~20×; must not be framed as universal |
| Index universal lifecycle dominance | `REJECTED` | mixed snapshot 0.768×; repeating rebuild ≈1 |
| Corrected snapshot competitive | `SUPPORTED` | wins mixed; fair digests |
| Repeating/short rebuild parity explained by effective locality | `SUPPORTED` | characterization: 1 graph digest; many no-ops |
| InTAS algorithmic generalization (bounded) | `SUPPORTED` (limited) | compatibility + supplementary timed panel |
| Accessibility / outage application | `SUPPORTED` (scoped) | `results/flagship/application/` |
| DART-EV-Cert performance GO | `REJECTED` | G5 COMPLETE_NO_GO_CLAIM |
| Manuscript submission readiness | `SUBMISSION_CANDIDATE_WITH_LIMITATIONS` | `paper/flagship/FINAL_AUDIT.md` |
| PDF compiled in-deposit | `BLOCKED_NO_TEX` | `paper/flagship/PDF_BUILD.md` |
