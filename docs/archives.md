# Archival recovery

The baseline source and result tree was tagged locally as `archive/pre-final-release` at `bd3f78e9a497af5e0ada44c367bfacdba9beedc3`, tree `01d4d8c6ce46d5fb45ff804037e5ef40a7b5809b`. A standalone ZIP contains the tracked baseline tree. Its readback verified all 68 corrected package artifacts. The historical `results/final` and `results/corrected` directories, their source reproductions, previous manuscripts, prompts, docs and analysis scripts can be recovered together at that revision. Twelve compact inputs used directly in the current results are retained byte for byte under `results/source/prior` with an explicit receipt.

The three checked portable ZIPs are under `%LOCALAPPDATA%/DART-EV-archives/pre-final-release-bd3f78e/` on the study machine. The [archive receipt](../results/verification/archives.json) records file counts, sizes and SHA-256 values. Verify each ZIP checksum before extracting. The raw ZIPs include per-member SHA-256 and lengths in `ARCHIVE_MANIFEST.json`. Every member was read back and rehashed before cleanup.

| ZIP | Contents | Restore destination |
| --- | --- | --- |
| baseline-tree.zip | Complete tracked baseline and both older publication packages | New scratch checkout |
| local-prior-raw-and-prompt.zip | Prior local raw simulator files and the researcher-supplied prompt bytes | Relative to the scratch checkout |
| final-release-raw.zip | New controls, probes, benchmark records, fitted-input cache and profiling receipts | Relative to the release checkout |

```powershell
git worktree add --detach C:/path/to/dart-ev-baseline archive/pre-final-release
Get-FileHash -Algorithm SHA256 -LiteralPath C:/path/to/final-release-raw.zip
Expand-Archive -LiteralPath C:/path/to/final-release-raw.zip -DestinationPath C:/path/to/release-checkout
```

The other archives checked at this task's start remain under `%LOCALAPPDATA%/DART-EV-archives/`. Earlier correction inputs and raw outputs are held in `realism-correction-31218479fe16`. Public-source licenses and the local trace restrictions remain applicable. [Prior archive receipt](../results/source/prior/raw_archive_receipt.json) · [Source provenance](data_provenance.md)
