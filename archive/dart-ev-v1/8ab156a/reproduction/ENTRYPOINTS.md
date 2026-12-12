# Reproduction entrypoints (historical freeze)

Frozen from commit `8ab156a180bcd98397c2d96d2edf62d9b972ae92` on `2026-12-12T23:03:44Z`.

Compact regeneration (does not rerun SUMO):

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
python -m pytest
dart-ev demo
dart-ev reproduce
python scripts/verify_final_release.py
python scripts/restore_local_archives.py verify
```

Live repository paths under `results/`, `configs/`, `docs/`, and `paper/` remain usable;
this archive is the historical authority snapshot for STEP 00.
