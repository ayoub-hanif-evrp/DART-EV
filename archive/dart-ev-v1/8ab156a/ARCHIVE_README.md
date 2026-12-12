# Archive dart-ev-v1 / 8ab156a

Historical freeze of the DART-EV scientific release before DART-EV-Cert research upgrades.

- **Sealed (UTC):** 2026-12-12T23:03:44Z
- **Git commit:** `8ab156a180bcd98397c2d96d2edf62d9b972ae92`
- **Branch:** `main`
- **Dirty working tree at freeze:** True
- **File count (manifest):** 145

## Contents

- `results/` — compact records, figures, tables, verification receipts (including negative/invalidated evidence)
- `configs/` — sealed protocols, locks, amendments
- `docs/` — model, provenance, claims, archives index (as of freeze)
- `paper/` — manuscript TeX/PDF/bib as of freeze
- root scientific docs (`README.md`, `FINAL_REPORT.md`, …)
- `reproduction/` — provenance, entrypoints, external local-archive inventory
- `dirty_untracked/` — scientific files present in the working tree but not in HEAD

## Integrity

```sh
python scripts/verify_dart_ev_v1_archive.py
```

Every `COPIED_VERIFIED` entry must match the live original path SHA-256 when that original still exists.
Generated archive-only files are checked against `manifest.json` only.

## Machine-local raw archives

Not copied into this directory. See `reproduction/local_archives_inventory.json`
and repository `docs/archives.md`. Default root: `%LOCALAPPDATA%/DART-EV-archives`.

## Policy

- Do not modify sealed members in place.
- New research outputs go under `results/v2/` (outside this archive).
- Do not treat this freeze as authorization to delete live `results/` paths.
