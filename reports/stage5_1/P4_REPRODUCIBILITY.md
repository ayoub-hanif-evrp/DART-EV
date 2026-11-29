# P4 evidence and independent access

The project publishes the approved protocol, approval record, lock, exact run manifest, physical control diagnostics, compact results, preliminary numerical verification, and a separate witness package on GitHub `main`. The checksum indexes identify the public and complete local archives. The public sample uses the registered audit criteria. It includes the complete stopped-control records for the first draw, recorded simulator manifests for the full panel, probe event and trajectory witnesses for the audit subset, and the numerical inputs and results. The complete archive preserves original whole-network simulator files, including the continuing controls, for every attempted run.

From a GitHub checkout, assemble and verify the downloaded public archive with the existing archive reader.

```text
python scripts/stage5_1_p3_r1_archive.py assemble p4_review_witnesses.tar.xz --parts results/stage5_1/p4/archive_parts
python scripts/stage5_1_p3_r1_archive.py verify p4_review_witnesses.tar.xz
```

The complete archive is `results/stage5_1/raw/p4-confirmatory-v1/p4_full_raw_evidence.tar.gz` in the research workspace. Compare its complete SHA-256 with `results/stage5_1/p4/full_archive_index.json`. The same verifier reads its internal member index and checks every payload member.

```text
python scripts/stage5_1_p3_r1_archive.py verify results/stage5_1/raw/p4-confirmatory-v1/p4_full_raw_evidence.tar.gz
```

An authorized independent reviewer can inspect the complete archive from the shared research workspace or an authorized transfer of the same archive to a review volume. Before transferring or extracting, allow space for the compressed file and the raw member bytes reported in its index. Verify the archive hash after transfer and carry out extraction in a review directory. The archive includes the pinned input hashes and source attribution. For a full physical replay, obtain the matching network and simulator, preserve absolute execution identities where specified by the environment, and restore the original pinned P2 training folder to the expected location. The public sample supports selective raw audits and exact numerical reproduction. A sample check has a smaller scope than a complete independent simulator replay.

The workspace command `python scripts/stage5_1_p4.py analyze` checks the committed lock and frozen files and regenerates analysis from the sealed ledgers and forecast issuance record. It does not launch SUMO. The standalone verification functions reconstruct numerical decisions on exact manifest keys using a different per-site oracle calculation. The P4 package and its preliminary checks are evidence for the separately authorized P5 review. They do not confer a P5 verdict or a manuscript publication decision.
