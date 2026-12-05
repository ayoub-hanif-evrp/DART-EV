# Presentation cleanup receipt

Date: 2026-12-05  
Scope: dependency-aware cleanup during the final results redesign.

## Archived then removed

Local ZIP: `%LOCALAPPDATA%/DART-EV-archives/presentation-final-cleanup/obsolete-active-tree.zip`  
ZIP SHA-256: `dfd2497d785ef06c5d48b55a8bc661ceb15d95bbd1e3a3f4baac4f97fda13510`  
Receipt: `results/verification/archives.json` → `presentation_final_cleanup`

| Path | Why removed |
| --- | --- |
| `results/verification/visual_review.json` | Superseded PNG review receipt (old figure names) |
| `results/verification/visual_review_step10.json` | Superseded Step 10 visual receipt |

Active replacement: `docs/package2_figure_visual_review.md`

## Retained despite age

- `src/dart_ev/incremental/plots.py` — locked release input (`configs/release.lock.json`); restored after archive probe
- All Package 2/3 compact deposits and negative findings
- `prompts/DART_EV_FINAL_CONSOLIDATION.md` and `prompts/DART_EV_FINAL_RESULTS_AND_CLEANUP.md`
- Immutable tag `research-final-v1`

## Active presentation set

6 main PNG + 3 supplementary PNG + 4 main tables + 3 supplementary tables (see `docs/final_release_inventory.md`).
