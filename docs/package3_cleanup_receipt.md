# Package 3 cleanup receipt

Date: 2026-12-04  
Scope: active-repository cleanup for final consolidation Package 3.

## Before inventory summary

- Tracked files: 244
- Top-level directories: `.github`, `configs`, `datasets`, `docs`, `examples`, `paper`, `prompts`, `results`, `scripts`, `src`, `tests` (+ ignored local caches/work dirs)
- Ignored local work/cache dirs detected and retained outside git scope: `.venv`, `.pytest_cache`, `tmp`

## Removed from active tree

These prompt files were superseded and removed from the active repository surface:

| Path | Bytes |
| --- | ---: |
| `prompts/DART_EV_CURSOR_FINAL_FIX.md` | 31,383 |
| `prompts/DART_EV_DECISIVE_FINAL_PROMPT.md` | 32,959 |
| `prompts/DART_EV_REVIEW_REVISION_PLAN.md` | 61,793 |
| `prompts/DART_EV_FINAL_RELEASE_PROMPT.md` | 32,498 |

Total removed prompt bytes: **158,633**

## Retained and rationale

- `prompts/DART_EV_FINAL_CONSOLIDATION.md`: retained as active authoritative consolidation spec.
- Historical scientific evidence and negative findings: retained in `results/source/**`, `results/verification/**`, and local archive receipts.
- Manuscript files under `paper/`: retained untouched by instruction.

## Evidence retention and restoration proof

- Historical baseline and raw archive index retained:
  - `docs/archives.md`
  - `results/verification/archives.json`
- Historical evidence remains recoverable via git history and archive receipts.
- No destructive history rewrite or force-push performed.

## Post-cleanup verification

Executed after cleanup:

- `python -m dart_ev.release_publication build`
- `python scripts/build_release_manifest.py`
- `python -m dart_ev.release_publication reproduce`
- `python scripts/verify_final_release.py`
- `pytest -q`

All commands completed successfully on local environment.
