# Historical release checks versus current source

`configs/release.lock.json` and `configs/release_active_amendment_01.json` are historical seals. Their hashes were not regenerated.

At `ac500b68ab6a4d32c8cb74aae63c85b653594121`, several locked inputs already differ from those seals, including `src/dart_ev/incremental/energy.py` and `src/dart_ev/realism/online.py`. `test_release_active_lock_amendment_is_explicit_and_narrow` therefore fails on the reviewed flagship tree. That failure is a current-source drift against an older amendment, not evidence that the sealed archive bytes changed.

validation_v1 adds a portable `DART_EV_ARCHIVES` override in `release_study.py`. That further changes an active input. Historical archive verification remains `scripts/verify_archive_integrity_v2.py` and `scripts/verify_final_release.py`. Current-source checks must be reported separately and must not rewrite the parent lock.

Run release verifiers in a scratch copy so sealed outputs are not rewritten by tests such as `tests/test_14rg.py`, which deposits into `results/v2/revised_pilot/`.

Local scratch results on this machine:

- `python -m pytest`: 1 failure, `test_release_active_lock_amendment_is_explicit_and_narrow`, because locked `energy.py` already differs from the historical amendment set.
- `dart-ev demo`: PASS.
- `dart-ev reproduce`: FAIL, `canonical checksum mismatch: paper/MANUSCRIPT.tex`. The committed manuscript is 9445 bytes; the release manifest expects 18911 bytes. `paper/MANUSCRIPT.tex` is marked assume-unchanged in this checkout.
- `scripts/verify_archive_integrity_v2.py`: ARCHIVE_INTEGRITY PASS, LIVE_DIVERGENCE PRESENT.
- `scripts/verify_final_release.py`: FAIL on the same manuscript and `paper/references.bib` checksums.

These failures are reported separately from the validation_v1 numerical checks. Sealed hashes were not regenerated.

