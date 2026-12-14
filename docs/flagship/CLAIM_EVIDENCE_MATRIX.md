# Flagship claim / evidence matrix

| Claim | Status | Evidence |
|---|---|---|
| Exact top-k thresholds + incremental repair (theory) | `SUPPORTED` (proof note) | `docs/flagship/THEORY.md`, `docs/theory.md`, tests |
| Snapshot digest must not include revision counter | `SUPPORTED` / fixed | `snapshot_cache.py`, `test_aba_content_hits_across_revision_counter` |
| Archive sealed bytes intact | `SUPPORTED` | `verify_archive_integrity_v2.py` ARCHIVE_INTEGRITY=PASS |
| Index beats maintained demand on repeating U2 long lifecycle | `SUPPORTED` (dev pilot) | `results/flagship/pilot/` median ~13.4× |
| Index beats selective demand on repeating U2 | `SUPPORTED` (dev pilot) | median ~3.46× |
| Index beats rebuild on repeating U2 | `SUPPORTED` (dev pilot) | median ~4.38× |
| Index wins on non-repeating progressive local vs rebuild | `REJECTED` (dev pilot) | rebuild/index median ~0.77× (rebuild faster) |
| Index vs selective on non-repeating local | `TIE` (dev pilot) | ~1.00× |
| Snapshot cache competitive end-to-end | `REJECTED` (current impl) | digest-dominated; 13–79× slower lifecycle |
| Certified exact beats demand (equal service) | `REJECTED` (v2 confirmatory) | preserve; not flagship |
| Phase 2 holdouts | `NOT_STARTED` | awaiting auth |

Historical package2 long-revision numbers remain separate historical evidence.
