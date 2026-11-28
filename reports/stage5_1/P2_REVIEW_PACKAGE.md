# P2 independent review package

The portable file `results/stage5_1/raw/p2-design-v1/stage5_1_p2_review_evidence.zip` contains representative direct P1 outputs and all eight P2 recurring training measurements. It holds 199 indexed members plus the index itself. Its SHA-256 and inventory are tracked in `results/stage5_1/p2/review_evidence_index.json`. The ZIP remains with the workspace raw evidence. The Git checkpoint contains the index, compact raw-derived witnesses, candidate manifest, apparatus and protocol.

## Contents

- P1 recurring and restricted Rush Hour matched controls, stopped-at-cutoff controls and real probe records, including a same-seed repeat and the largest positive background-arrival example.
- The original Rush Hour saved-state file, failed restored no-probe comparison and restored probe comparison. The fixture contributes a valid trip, a SUMO-logged teleport and a tracked horizon censoring record.
- Original per-process manifests and commands, configuration, event frames, timestamps, route and trip XML, observation outputs and simulator logs. The archive includes the necessary pinned network and generated demand for these representative runs. The original P1 aggregate analysis remains separately versioned in Git.
- All eight recurring P2 training edge-measure XML files, with their exact demand, event stream, vehicle route, simulator command and run-manifest witnesses. The frozen design and common connector geometry are included.

Casablanca-SUMO v2.2 is pinned by DOI and file checksums in `provenance.json`. Network and demand attribution applies to the packaged copies. The network uses OSM data. The archive's field and path map distinguishes original SUMO records from compact derived witnesses. Rebase the original configuration's relative file locations to local extracted inputs before a new simulation. Exact bytes remain available for verification.

## Verify without the result aggregator

The verifier uses Python's standard library and reads the archive directly. Compare the whole-archive hash against the tracked index and every member against the internal index. On the original workspace, the P1 independent full-panel verifier remains available separately.

```powershell
Get-FileHash -Algorithm SHA256 results/stage5_1/raw/p2-design-v1/stage5_1_p2_review_evidence.zip
python scripts/stage5_1_p2_review_package.py --verify results/stage5_1/raw/p2-design-v1/stage5_1_p2_review_evidence.zip
```

For a manual verification, read the `stage5_1_probe` record in the chosen recurring Rush Hour tripinfo file and the corresponding vehicle-route record. Reconcile requested departure 900 s, actual insertion, duration, arrival and lane positions. Compare `samples.json` at 900 s and the first 900 event frames to the no-probe records. In the matched restore example, compare the 300 raw frames after 900 s. The first differing frame is at 912 s and 249 frames differ. Compare the raw teleport start and end ID in the fixture to the warning log, and examine the separate `arrival=-1` censored witness.

For P2, read any training `edge_data.xml` in the archive. Sum the nine affected edges' records over the five complete bins that end at a fixed cutoff. Recompute entering counts, vehicle-second-weighted speed and halted time. The verifier recomputes these values and per-link posted-cap headroom from raw XML and the archived network. The SHA-256 index lets a reviewer reproduce the calculation from a specific source record. The public compact witnesses do not establish later study effects.

## Recreate the P2 checkpoint inputs

With the reviewed Windows SUMO 1.28.0 binary, its TraCI tools on the Python path and the pinned input network and source demand present, run these commands in order. The training command is limited to the four recurring training draws and stops at the two cutoffs. The other commands use geometry or existing raw data.

```powershell
python scripts/stage5_1_p2_training.py
python scripts/stage5_1_p2_screen.py
python scripts/stage5_1_p2_geometry.py
python scripts/stage5_1_p2_review_package.py
```

Fresh simulator processes record a fresh invocation and timestamps. Such evidence will have different file and archive hashes even if the measured quantities agree. Preserve the approved artifact and compare new measurements in a separately versioned review. Review happens before a pilot can start.
