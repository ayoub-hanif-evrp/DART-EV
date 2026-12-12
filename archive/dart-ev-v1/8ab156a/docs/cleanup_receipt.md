# Cleanup receipt

Every removal below was archived first into a local ZIP whose members were read back and checked against SHA-256. Receipts are in `results/verification/archives.json`. All removed files also remain in git history. The archives are machine-local (default root `%LOCALAPPDATA%/DART-EV-archives`, or `$DART_EV_ARCHIVES`); they are not uploaded and no DOI is claimed.

## Final simplification (2026-12-06)

ZIP: `final-simplification/obsolete-active-tree.zip`, SHA-256 `ce52a62e1231cdb11d89736b3e5a6cdd046a55e9a3ed1c2685874b704e5f7cb4`, 26 members including `ARCHIVE_MANIFEST.json`. Receipt block: `final_simplification`. Created with `scripts/archive_obsolete.py`.

| Removed | Reason |
| --- | --- |
| `results/figures/main/F01_method.png` and its plotting function | Method figure withdrawn; the researcher will prepare it |
| `F02_study_area.png`, `F04_repeated_revisions.png`, `F05_short_lifecycle.png`, `F06_physical_validation.png` | Replaced by the five-figure set (rectangle locator, duplicate panels, log axis and clipped scatter removed) |
| `results/figures/supplementary/S01`–`S03` | Supplementary figures dropped; their content is in the supplementary tables |
| Old main tables `T01`–`T04` and supplementary `ST01`–`ST03` | Replaced by the four main and three supplementary tables |
| `results/source/prior/study_map_lonlat.json`, `scripts/_build_study_map_lonlat.py` | Replaced by the metric deposit `study_area_map.json` and `scripts/build_study_area_map.py` |
| `prompts/DART_EV_FINAL_CONSOLIDATION.md`, `prompts/DART_EV_FINAL_RESULTS_AND_CLEANUP.md` | Completed development prompts |
| `docs/final_fix_progress.md` | Outdated progress ledger |
| `docs/package2_figure_visual_review.md` | Replaced by `docs/figure_visual_review.md` |
| `docs/presentation_cleanup_receipt.md`, `docs/package3_cleanup_receipt.md` | Folded into this receipt |
| `scripts/archive_presentation_obsolete.py`, `scripts/archive_final_consolidation_obsolete.py` | One-shot scripts replaced by `scripts/archive_obsolete.py` |

Added: `results/source/prior/study_area_map.json` (built offline from the local Casablanca-SUMO network and the pinned OpenStreetMap coastline response `results/source/prior/osm_coastline_casablanca.json`).

Kept: `src/dart_ev/incremental/plots.py` (pinned by `configs/release.lock.json`), all compact evidence, negative and invalidated results, protocol locks and the manuscript.

## Presentation cleanup (2026-12-05)

ZIP: `presentation-final-cleanup/obsolete-active-tree.zip`, SHA-256 `dfd2497d785ef06c5d48b55a8bc661ceb15d95bbd1e3a3f4baac4f97fda13510`. Receipt block: `presentation_final_cleanup`. Removed `results/verification/visual_review.json` and `results/verification/visual_review_step10.json` (superseded figure review receipts).

## Package 3 consolidation (2026-12-04)

ZIP: `final-consolidation-package3/obsolete-active-tree.zip`, SHA-256 `b8e91ce4da30274f5ced1bdddaaa1737d23771a56bef020a7f99a71097db014b`. Receipt block: `final_consolidation_package3`. Removed superseded review ledgers (`docs/review_revision_progress.md`, `docs/review_action_matrix.md`) and sealed one-shot scripts (`build_validated_claims.py`, `freeze_package2_protocol.py`, `freeze_benchmark_protocol.py`, `benchmark_preflight.py`, `menu_repricing_diagnostic.py`); 81,894 bytes. Untracked scratch files (683,209 bytes) were deleted without archiving.

## Restoring a file

```powershell
python -c "import zipfile,pathlib,os; root=pathlib.Path(os.environ.get('DART_EV_ARCHIVES', pathlib.Path(os.environ['LOCALAPPDATA'])/'DART-EV-archives')); print(zipfile.ZipFile(root/'final-simplification'/'obsolete-active-tree.zip').namelist())"
```
