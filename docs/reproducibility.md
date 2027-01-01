# Reproduce the release

The manuscript catalog is rebuilt and checked with:

```sh
python -m dart_ev.flagship.manuscript_gallery
python -m dart_ev.flagship.manuscript_gallery --check
dart-ev reproduce
```

## Compact publication package

From the repository root, install Python 3.11 or 3.12 and the version-pinned environment. The evidence generator independently re-derives the matched and fresh statistics from compact per-case JSON/CSV records and per-worker timings. It verifies the protocol and release hashes and rebuilds the results, tables, manuscript values and PNGs into an ignored working directory. This compact regeneration is **not** a rerun of the SUMO experiments; it re-derives every published number from the deposited compact records.

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
python -m pytest
dart-ev demo
dart-ev reproduce
python scripts/verify_final_release.py
python scripts/verify_unit_correction.py
python scripts/restore_local_archives.py verify
python scripts/build_replication_bundle.py
```

Compact reproduction uses **relative repository paths only** and does not require `%LOCALAPPDATA%`. The deposit-ready index is `results/verification/replication_bundle.json` (code ref, compact deposit counts, raw archive index, commands, license status). Raw SUMO trees are **local-only**; see [Archives](archives.md). No Zenodo upload or DOI is claimed by this campaign.

### Integrity policy (review step 3)

Deposit checksums in `results/verification/release_manifest.json` are SHA-256 over **canonical bytes** (`dart_ev.release_integrity`): UTF-8 text payloads are normalized to LF line endings before hashing, binary payloads (PNG, PDF, gzip) are hashed raw, and `bytes` is the canonical byte count. Committed git blobs already satisfy this policy (`.gitattributes` pins `eol=lf` under `results/`), so verification passes identically on a fresh Linux or Windows checkout and in a Windows working tree whose generators last wrote CRLF. Raw working-tree byte hashing was the root cause of the public CI failure at `f28118d` (`package checksum mismatch: results/source/comparator_verification.json` on Ubuntu while Windows passed). After regenerating deposited artifacts, refresh the manifest with `python scripts/build_release_manifest.py`; it refuses missing expected files, refuses deposited-category files it does not cover, and never hashes itself. `scripts/verify_final_release.py` additionally recomputes the manuscript values, the corrected Wh decisive statistics (15 positive / 6 zero of 21 cells; 160 coverage cells; 120 fresh workers; witness replays split executed / failed / not-applicable) and the unit reconciliation — checksum equality alone is not the verification. PNG resolution, dimensions and count are checked on reproduction. The committed PNGs and the (researcher-owned, not rebuilt here) manuscript files are covered by the deposit manifest as read-only evidence. Building the paper is not part of reproduction and is not required to verify any number in this repository.

Historical release inputs remain immutable in `configs/release.lock.json`. Active compact reproduction uses the versioned amendment `configs/release_active_amendment_01.json`, which binds the parent lock digest and permits only one approved source delta (`src/dart_ev/realism/online.py`) with explicit old/new hashes and rationale. This does **not** claim a rerun of the historical SUMO experiments; it separates historical-lock semantics from current-code compact verification.

## Raw evidence and experiment repetition

Restore the archived working files using [Archives](archives.md) and `scripts/restore_local_archives.py` (`DART_EV_ARCHIVES` overrides the default archives root). The inputs include the unchanged previous fitting traces, station approaches, SUMO 1.28.0 executable and the original Casablanca-SUMO files. Use the pinned network and demand with their recorded SHA-256 values. If the redistributable scenario data are missing, run `python scripts/fetch_casablanca.py`. The local archive is separate from Git and is **not publicly available** unless the researcher later authorizes a deposit. Measured trajectories containing personal GPS were kept out of the publication deposit.

Review-campaign raw trees (Step 5 menu diagnostic, Step 8 physical panel, plus fair-campaign / decisive-fresh scratch) were archived under `review-revision-step9/` with per-member checksums before cleanup authorization. Compact numerical deposits for Steps 7–8 already live in `results/source/` and the release manifest.

```sh
python -m dart_ev.release_publication raw-audit
python -m dart_ev.realism.release_study horizons
python scripts/profile_release.py
python scripts/profile_release.py query-counts
python -m dart_ev.realism.release_benchmark
```

## Decisive panel (final experiment)

The panel design was frozen in `configs/decisive_manifest.json` before any run. It reuses the sealed release inputs (the runner refuses to start if the frozen protocol hashes differ) and writes compact row/summary JSON only.

```sh
python -m dart_ev.realism.decisive run
python -m dart_ev.realism.decisive analyze
python scripts/build_release_manifest.py
```

Timings are in-process medians over three repeats with rotated method order; every exact method's thresholds and one witness per part are cross-checked inside the run, and any disagreement raises instead of being recorded. After regenerating deposited artifacts (figures, tables, manuscript values), refresh the deposit checksums with `scripts/build_release_manifest.py` and re-run `python scripts/verify_final_release.py`.

The completion amendment (`configs/decisive_amendment_01.json`, frozen before execution) adds a fresh-process replication, extension cells, a comparator harness, a bounded SUMO diagnostic and the PDF build:

```sh
python scripts/verify_comparators.py
python -m dart_ev.realism.decisive_extensions
python -m dart_ev.realism.decisive_fresh run
python -m dart_ev.realism.decisive_fresh analyze
python -m dart_ev.realism.menu_diagnostic
tectonic paper/MANUSCRIPT.tex --outdir paper
```

The fresh-process workers checkpoint into the ignored `tmp/decisive_fresh` directory and assemble `results/source/decisive_fresh_rows.json`. Each checkpoint carries the SHA-256 of the sealed protocol files; resume reuses only checkpoints whose (sequence, repeat, method, protocol hash) identity verifies, stale or extra scratch files abort assembly, and worker failures/timeouts (600 s cap) are reported as an explicit job list with nothing assembled. Peak memory per worker is the process lifetime peak in MiB (Windows peak working set; POSIX `ru_maxrss`), portable across the CI matrix. The SUMO diagnostic (4 controls + 8 probes, seeds 289001–289007) needs `SUMO_HOME` set; raw trees were archived from `tmp/menu-diagnostic` into the local Step 9 ZIP. Re-running `decisive analyze` never erases the `part1_fresh_process` block owned by `decisive_fresh analyze`. Tectonic is a single local binary; the manuscript is 7 pages under the provisional layout and is researcher-owned (not regenerated by the verification commands above).

## Fair campaign and Step 8 physical panel (review steps 7–8)

Sealed fair-benchmark jobs (Step 7) regenerate analysis from deposited `results/source/fair_campaign/` without re-running the campaign:

```sh
python -m dart_ev.realism.fair_campaign analyze
```

Full confirmatory re-execution needs the frozen protocol/lock and is expensive; per-job scratch is in the local `fair-campaign-scratch.zip`. Step 8 both-rank / near-deadline SUMO validation:

```sh
python -m dart_ev.realism.physical_validation_step8 analyze
# raw restore (local-only):
python scripts/restore_local_archives.py extract step8-physical-raw.zip tmp/step8-physical
```

Do not mix compact deposit verification with a claim that raw trees are publicly downloadable.

## Licensing (release decision required)

No software license has been chosen for this repository: there is no `LICENSE` file and `pyproject.toml` declares none. This is a **release decision required** from the researcher; suitable permissive options to consider are MIT, BSD-3-Clause or Apache-2.0. No license is applied by the revision campaign. Data provenance and third-party terms (OpenStreetMap/ODbL-derived geometry, SUMO as an external tool, charging-site listing sources) are recorded in [Data provenance](data_provenance.md); unverified redistribution terms stay flagged there and in step 9 of the revision ledger.

Use a scratch checkout for full simulator reruns. Restore the training archive and the pinned `tmp/final-release/fitted.json` from the evidence ZIP. For a fresh simulator repeat, move the three committed files `release_forecasts.json`, `release_outcomes.json` and `release_traces.json.gz` from the scratch checkout's `results/source` into its ignored `tmp` directory. Start with no restored `tmp/final-release/physical` and call `python -m dart_ev.realism.release_study physical`. For new process timings, start with no restored `tmp/final-release/benchmark` and use the matched controls in that scratch checkout. These caches are restored for an audit of the deposited runs. The program verifies the sealed plan and refuses to mix case manifests or outcomes. New wall times, clocks and executable metadata belong in the scratch evidence.

The computational interval uses sequence clusters, not process repeats as independent traffic observations. The physical interval resamples whole matched demand draws. Data handling, assumptions and the known measurement boundaries are recorded in the protocol and provenance. [Frozen protocol](release_protocol.md) · [Data provenance](data_provenance.md) · [Archive restore](archives.md)
