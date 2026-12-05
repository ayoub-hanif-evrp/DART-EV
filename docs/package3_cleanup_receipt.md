# Package 3 cleanup receipt

Date: 2026-12-04  
Scope: dependency-aware active-repository cleanup for final consolidation Package 3.

## Inventory method

1. Enumerated active tree sizes excluding `.git`, `.venv*`, `__pycache__`, `tmp`.
2. Counted textual references to each `scripts/*.py` and `src/dart_ev/realism/*.py` module from `.py/.md/.json/.yml`.
3. Classified paths as active runtime, active evidence, documentation, optional replication input, historical, or disposable.
4. Archived historical-but-obsolete active-tree material **before** removal; verified member SHA-256 round-trip.

## Archived then removed from the active tree

Local ZIP: `%LOCALAPPDATA%/DART-EV-archives/final-consolidation-package3/obsolete-active-tree.zip`  
ZIP SHA-256: `b8e91ce4da30274f5ced1bdddaaa1737d23771a56bef020a7f99a71097db014b`  
Receipt block: `results/verification/archives.json` → `final_consolidation_package3`

| Path | Bytes | Why removed from active tree |
| --- | ---: | --- |
| `docs/review_revision_progress.md` | 45,405 | Superseded campaign ledger; replaced by `docs/final_fix_progress.md` |
| `docs/review_action_matrix.md` | 8,164 | Superseded review tracker; active claims live in `claim_evidence_matrix.md` / `validated_claims.json` |
| `scripts/build_validated_claims.py` | 6,965 | One-shot outdated claims builder (0 active refs); claims now maintained in deposit |
| `scripts/freeze_package2_protocol.py` | 2,605 | One-shot; Package 2 lock already sealed |
| `scripts/freeze_benchmark_protocol.py` | 2,094 | One-shot; review benchmark lock already sealed |
| `scripts/benchmark_preflight.py` | 6,937 | One-shot preflight for sealed protocol |
| `scripts/menu_repricing_diagnostic.py` | 9,724 | One-shot diagnostic; compact deposits retained |

Archived obsolete bytes (payload members excluding manifest): **81,894**  
ZIP bytes on disk: **32,373**

Restoration proof: extracted `docs/review_revision_progress.md` and `scripts/freeze_package2_protocol.py` from the ZIP and matched archived SHA-256 values.

## Disposable scratch removed (not archived)

| Path | Bytes |
| --- | ---: |
| `tmp_sum_311.json` | 170,487 |
| `tmp_sum_311b.json` | 170,457 |
| `tmp_sum_312.json` | 170,477 |
| `tmp_sum_312b.json` | 170,457 |
| `tmp_cleanup_audit.py` | 1,331 |

Disposable scratch bytes: **683,209**

## Retained and rationale

- `prompts/DART_EV_FINAL_CONSOLIDATION.md`: active authoritative consolidation spec.
- Active evidence under `results/source/**` and `results/verification/**`, including historical invalid Step 7 ratios and negative findings.
- Active verification/generation scripts: `verify_final_release.py`, `build_release_manifest.py`, `restore_local_archives.py`, `archive_review_raw.py`, `archive_final_consolidation_obsolete.py`, unit/exactness verifiers, Casablanca fetch, profile/replication helpers.
- All `src/dart_ev/**` modules retained (still referenced by campaigns/tests/publication).
- Manuscript under `paper/`: untouched.
- Optional large Casablanca raw/extracted trees remain gitignored local replication inputs.

## Bytes reclaimed from active git tree

Tracked removals above: **81,894** bytes of obsolete docs/scripts.  
Untracked scratch cleanup: **683,209** bytes.

## Post-cleanup verification targets

- `python -m dart_ev.release_publication build`
- `python scripts/build_release_manifest.py`
- `python -m dart_ev.release_publication reproduce`
- `python scripts/verify_final_release.py`
- `pytest -q`
- Python 3.11 compact reproduce
- Authorized push + public CI 4/4 for the pushed SHA

## Final closure note (research-final-v1)

No additional obsolete active-tree removals were required after Package 3. Closure added only the matched long-revision maintained-demand amendment evidence, refreshed figures/tables/docs, and the final release inventory. Historical compact deposits and negative findings remain in the active evidence tree for reproducibility.

## Presentation cleanup note

Superseded visual-review receipts were archived under `%LOCALAPPDATA%/DART-EV-archives/presentation-final-cleanup/` before removal. `src/dart_ev/incremental/plots.py` remains because it is pinned by `configs/release.lock.json`. Figure/table filenames were remapped in the release manifest; method and experimental outcomes were unchanged.
