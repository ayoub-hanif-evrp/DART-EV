# P5 audit reproduction and evidence access

P5 independently reconstructs the locked P4 results from original simulator bytes. The full local archive and GitHub witness package serve different review scopes. The verified archive contains every P4 run and the historical cutoff witnesses. The GitHub witness package contains the recorded execution manifests and the registered raw sample. Use the complete archive for a full audit. [P4 evidence access](P4_REPRODUCIBILITY.md) · [Full archive index](../../results/stage5_1/p4/full_archive_index.json)

## Full independent review

Run these commands from the repository root with the pinned Python environment and the original SUMO executable available. The complete audit takes the archived and checked-out raw bytes as its inputs and starts zero confirmatory simulations. The complete local archive is `results/stage5_1/raw/p4-confirmatory-v1/p4_full_raw_evidence.tar.gz`. The companion `runs`, `inputs` and analysis records in that workspace mirror must match the archive for every file consumed. Its SHA-256 and all member hashes are compared with the external frozen index. The completed audit uses the existing mirror to avoid another 54.8 GB extraction.

```text
python scripts/stage5_1_p5_archive.py
python scripts/stage5_1_p5_raw.py --workers 4
python scripts/stage5_1_p5_controls.py
python scripts/stage5_1_p5_forecasts.py
python scripts/stage5_1_p5_statistics.py
```

For complete access outside the original workspace, use the approved review volume described in the P4 access notes. Verify the tarball SHA-256 before accessing files and allow space for the compressed and uncompressed data. Restore extracted `runs`, `inputs` and top-level raw records to the P4 raw path. Restore the `historical` subtree to `results/stage5_1/raw/p2-design-v1/training/`. The canonical GitHub P4 compact files supply the external index and the locked configuration. The raw audit also reads the pinned Casablanca-SUMO network, original Rush Hour demand and executable. Obtain or transfer the identified originals and verify their hashes first. Keep any owner-authorized transfer separate from the original archive and its checksum record. A GitHub witness download can verify its sample scope without those full-file copies.

The raw audit compares identity, clocks, lane traces, observed states, geometry and common cutoff records. Forecast reconstruction reads four historical and 40 matched stopped observations and compares the separately recomputed predictions with the issued file checksum. The decision audit takes primary-equivalent costs from the exact originally issued bytes after independent forecast verification. This preserves the locked minimax tie rule even if decimal reconstruction differs at rounding precision. The statistical checker enumerates alternatives grouped by site and calculates the second per-site order statistic as the two-site oracle. It reconstructs draw intervals and bootstrap multiplicity independently. Any material differences go in new audit files with original and rebuilt values. P4 files remain untouched.

## Tables and figures from the compact evidence

```text
python scripts/stage5_1_p5_figures.py
python scripts/stage5_1_p5_manifest.py --verify
```

The renderer takes the checked-in map vertices and independently verified numeric tables. `--prepare` additionally regenerates the map sources using the pinned SUMO network. Figures use PDF vector export and PNG previews. For a clean-checkout integration check, invoke the existing toy fixture through this P5 wrapper in a new scratch directory. The commands launch no evaluation traffic.

```text
python scripts/stage5_1_p5_fixture.py --scratch fixture-review-scratch --report fixture-review.json
```

The clean-checkout record states which tables and figures regenerated, which fixture gates executed, and the exact scope of the check. The finalized P5 manifest binds audit scripts, the prior scientific lock, tables, ledger and figures. It uses normalized UTF-8 line endings for text and byte hashes for binary files. [P5 evidence manifest](../../results/stage5_1/p5/results_manifest.json)
