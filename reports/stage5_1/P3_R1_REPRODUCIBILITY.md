# P3-R1 reviewer instructions

The fresh-control, historical-input and probe-witness archives use ordered GitHub parts. Each `parts.json` specifies a SHA-256 and byte count for every part and for the reconstructed archive. The reconstructed archive contains a second SHA-256 index for its members. The complete 2.06 GB raw simulation archive remains under `results/stage5_1/raw/p3-r1-v1/p3_r1_full_raw_evidence.tar.gz` in the research workspace. Its external index records the full archive digest and each of the 2,114 verified member digests. [Full archive checksum index](../../results/stage5_1/p3_r1/full_raw_evidence_index.json)

From the repository root, reconstruct the public archives and check their contents.

```text
python scripts/stage5_1_p3_review.py --assemble results/stage5_1/p3_r1/gate_archive_parts --archive p3_r1_gate_evidence.tar.xz
python scripts/stage5_1_p3_r1_archive.py assemble p3_r1_historical_cutoff.tar.xz --parts results/stage5_1/p3_r1/historical_archive_parts
python scripts/stage5_1_p3_r1_archive.py assemble p3_r1_probe_witnesses.tar.xz --parts results/stage5_1/p3_r1/probe_archive_parts
python scripts/stage5_1_p3_r1_archive.py witnesses p3_r1_probe_witnesses.tar.xz
```

The first command independently reconstructs matched IDs, duration changes, weighted speeds, phase states, simulator seeds and lane limits from exact SUMO outputs. The last reconstructs all published probe identities, actual timing, route geometry and endpoint positions from the portable raw witnesses. The portable package preserves manifest, config and command records, exact XML element data, observed probe steps, exposure samples and the compact numerical outputs. Full all-vehicle trajectories, background event streams and complete aggregate outputs for every branch are in the complete workspace archive. The public gate archive contains complete unmodified background outputs for all 12 no-probe controls.

Extract the first two archives into separate `review_gate` and `review_history` directories to verify predictions without executing SUMO. The historical archive includes the four original 1440 s training records. The gate archive contains the six stopped current-data sources. The command below uses a decimal reconstruction of supported raw bins and physical link clocks for all 168 route forecasts and the five methods. The independent script reads the geometry and exact job keys recorded in `plan.json`.

```text
mkdir review_gate
mkdir review_history
tar -xf p3_r1_gate_evidence.tar.xz -C review_gate
tar -xf p3_r1_historical_cutoff.tar.xz -C review_history
python -c "import sys,json; from pathlib import Path; sys.path.insert(0,'scripts'); from stage5_1_p3_r1_review import verify_predictions; g=Path('review_gate'); p=Path('results/stage5_1/p3_r1/factorial_predictions.json'); print(verify_predictions(json.loads((g/'plan.json').read_bytes()),json.loads(p.read_bytes()),g,Path('review_history/historical')))"
```

The archive attribution identifies the Casablanca-SUMO v2.2 source and network license. Use the network hash in the frozen plan to obtain the exact network for an independent SUMO replay or the full physical cross-check. The pre-outcome configuration uses the validated SUMO 1.28.0 executable. The GitHub archives and the complete local index pertain to P3-R1 only. Confirmatory demand, predictions and outcomes remain sealed.
