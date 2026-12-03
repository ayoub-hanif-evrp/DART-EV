# Reproduce the release

## Compact publication package

From the repository root, install Python 3.11 or 3.12 and the version-pinned environment. The evidence generator independently re-derives the matched and fresh statistics from compact per-case JSON/CSV records and per-worker timings. It verifies the protocol and release hashes and rebuilds the results, tables, manuscript values and PNGs into an ignored working directory. Numerical and text output must match byte for byte. PNG resolution, dimensions and count are checked on reproduction. The committed PNGs and compiled manuscript are covered by the deposit manifest.

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
python -m pytest
dart-ev demo
dart-ev reproduce
python scripts/verify_final_release.py
```

Build the paper with Tectonic or an equivalent LaTeX configuration. The layout is provisional for DTA 2027.

```sh
cd paper
tectonic MANUSCRIPT.tex
```

## Raw evidence and experiment repetition

Restore the archived working files using the archive instructions. The inputs include the unchanged previous fitting traces, station approaches, SUMO 1.28.0 executable and the original Casablanca-SUMO files. Use the pinned network and demand with their recorded SHA-256 values. If the redistributable scenario data are missing, run `python scripts/fetch_casablanca.py`. The local archive is separate from Git. Measured trajectories containing personal GPS were kept out of the publication deposit.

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

The fresh-process workers checkpoint into the ignored `tmp/decisive_fresh` directory and assemble `results/source/decisive_fresh_rows.json`. The SUMO diagnostic (4 controls + 8 probes, seeds 289001–289007) needs `SUMO_HOME` set and keeps raw trees in `tmp/menu-diagnostic`. Tectonic is a single local binary; the manuscript is 7 pages under the provisional layout.

Use a scratch checkout for full simulator reruns. Restore the training archive and the pinned `tmp/final-release/fitted.json` from the evidence ZIP. For a fresh simulator repeat, move the three committed files `release_forecasts.json`, `release_outcomes.json` and `release_traces.json.gz` from the scratch checkout's `results/source` into its ignored `tmp` directory. Start with no restored `tmp/final-release/physical` and call `python -m dart_ev.realism.release_study physical`. For new process timings, start with no restored `tmp/final-release/benchmark` and use the matched controls in that scratch checkout. These caches are restored for an audit of the deposited runs. The program verifies the sealed plan and refuses to mix case manifests or outcomes. New wall times, clocks and executable metadata belong in the scratch evidence.

The computational interval uses sequence clusters, not process repeats as independent traffic observations. The physical interval resamples whole matched demand draws. Data handling, assumptions and the known measurement boundaries are recorded in the protocol and provenance. [Frozen protocol](release_protocol.md) · [Data provenance](data_provenance.md) · [Archive restore](archives.md)
