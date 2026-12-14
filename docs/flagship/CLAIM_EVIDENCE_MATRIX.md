# Flagship claim / evidence matrix

| Claim | Status | Evidence |
|---|---|---|
| Exact top-k thresholds + incremental repair (theory) | `SUPPORTED` (proof note) | `docs/flagship/THEORY.md`, `docs/theory.md`, tests |
| Snapshot digest must not include revision counter | `SUPPORTED` / fixed | `snapshot_cache.py`, `test_aba_content_hits_across_revision_counter` |
| Fair snapshot memo before payload + scenario identity | `SUPPORTED` | `PREFLIGHT_SNAPSHOT.md`; U2 retest snapshot faster than index |
| Archive sealed bytes intact | `SUPPORTED` | `verify_archive_integrity_v2.py` ARCHIVE_INTEGRITY=PASS |
| Phase 2 holdouts correctness (equal thresholds) | `SUPPORTED` | 300/300 ok; 0 mismatches; `summary.json` PASS |
| Index beats demand-maintained on repeating local holdouts | `SUPPORTED` | median ~20.3×; 6/6 wins |
| Index beats selective-demand on repeating local holdouts | `SUPPORTED` | median ~1.38×; 6/6 wins |
| Index beats rebuild on repeating local holdouts | `TIE` / not claimed | median ~0.998×; 3/6 wins |
| Index beats corrected snapshot on repeating local | `SUPPORTED` (modest) | median ~1.43×; 6/6 wins |
| Index vs fastest baseline on repeating local | `TIE` | fastest≈rebuild≈index |
| Index on non-repeating local vs all principal baselines | `SUPPORTED` | rebuild ~2.29×; selective ~1.83×; demand/snapshot ~19× |
| Index dominates mixed local/broad vs all baselines | `REJECTED` | snapshot median 0.77× (faster); rebuild 0.96× |
| Index beats demand + selective on mixed | `SUPPORTED` (scoped) | demand ~1.27×; selective ~1.61× |
| Origin-count sensitivity preserves demand advantage | `SUPPORTED` | demand ~10.7×; selective ~1.46× |
| Corrected snapshot is a competitive baseline | `SUPPORTED` | wins mixed; competitive on repeating after fair digests |
| InTAS algorithmic generalization (compact panel) | `SUPPORTED` (limited) | 40-rev panel; 0 mismatches; not isolated confirmatory |
| Accessibility / outage resilience application (Casablanca) | `SUPPORTED` (scoped) | `results/flagship/application/`; R_(k+f); disclosed limits |
| Universal lifecycle dominance of index-topk | `REJECTED` | mixed + rebuild ties refute universality |
| Certified exact beats demand (equal service) | `REJECTED` (v2 confirmatory) | preserve; not flagship |
| Phase 3 manuscript | `NOT_STARTED` | STOP after Phase 2 pending review |

Historical package2 long-revision numbers remain separate historical evidence.
