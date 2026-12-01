# Reproduce the corrected release

## Compact artifacts

Create a Python 3.11 or 3.12 environment, install the locked package, then run the correction command. It checks the release SHA-256/length manifest, checksums the immutable model and protocol sources, regenerates all numerical files and renders 11 PNG and vector figures. It writes outputs below results/corrected/reproduced. The previous release under results/final has independent receipts and its original reproduction path.

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
python -m pytest
python -m dart_ev.realism_cli reproduce
python scripts/verify_correction.py
dart-ev reproduce
```

The compact result files include per-case forecasts, case statuses, summarized signed measurements, timed worker answers, protocol/input hashes and source metadata. The raw audit reads the original battery, tripinfo, vehroute, event and SUMO state bytes via the separate local raw archive. The [archive receipt](../results/corrected/raw_archive_receipt.json) gives paths relative to `%LOCALAPPDATA%` and hashes of the sibling per-file manifests. Verify the manifest digest and the individual SHA-256 values before restoring the archive's `raw` directory to `results/corrected/raw`, then invoke `python -m dart_ev.realism_cli raw-audit`. The archive is local to the experiment machine. The compact result checks run without it.

## Independent simulator repetition

Recover the original source ZIP to datasets/casablanca_sumo/raw or run python scripts/fetch_casablanca.py. SUMO 1.28.0 and its TraCI tools are required. The release used the Windows binary SHA recorded in baseline_receipt.json; other platforms may produce different simulation bytes or timings. Plan and replay identities are immutable within an execution. A new repetition uses its own namespace to avoid rewriting the sealed results.

```sh
python scripts/fetch_casablanca.py
python -m dart_ev.realism_cli replicate --output tmp/realism-replication
```

Replication reconstructs the study geometry, fits the same eight labeled draws, checks separate tuning samples, uses the frozen estimator/precision rule, and runs the same 12 validation draws with the assigned scheduling and separate probes. New runtime clocks and manifests are expected to differ. It is a repeat of the experiment, not a new untouched sample. The archived Windows benchmark uses a new process per method/run after all simulator probes finish. The time-expanded inputs and forecast/diff measurements are indexed in the raw receipts. To regenerate that benchmark locally with the original fitting and tuning bytes restored, use python -c "from dart_ev.realism.computational import run; run('.')". Matching source hashes and same-location stored case IDs protect the original worktree. Do not replace the published outputs with new timings.

## Paper

Run the compact reproduction command to regenerate the paper's numeric inputs. Use tectonic CORRECTED_MANUSCRIPT.tex from paper with available TeX fonts. The separate prior manuscript remains bound to its original evidence. The current provisional styling reflects official author instructions as checked on 1 December 2026. [DTA 2027 submissions](https://dta2027.org/submissions/) · [Key dates](https://dta2027.org/key-dates/)
