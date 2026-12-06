# Archival recovery

The baseline source and result tree was tagged locally as `archive/pre-final-release` at `bd3f78e9a497af5e0ada44c367bfacdba9beedc3`, tree `01d4d8c6ce46d5fb45ff804037e5ef40a7b5809b`. A standalone ZIP contains the tracked baseline tree. Its readback verified all 68 corrected package artifacts. The historical `results/final` and `results/corrected` directories, their source reproductions, previous manuscripts, prompts, docs and analysis scripts can be recovered together at that revision. Twelve compact inputs used directly in the current results are retained byte for byte under `results/source/prior` with an explicit receipt.

**Public availability:** these archives are **machine-local**. They are not uploaded to Zenodo and no DOI is claimed. Set `DART_EV_ARCHIVES` to override the default root `%LOCALAPPDATA%/DART-EV-archives`.

## Pre-final-release ZIPs

The three checked portable ZIPs are under `%LOCALAPPDATA%/DART-EV-archives/pre-final-release-bd3f78e/` on the study machine. The [archive receipt](../results/verification/archives.json) records file counts, sizes and SHA-256 values. Verify each ZIP checksum before extracting. The raw ZIPs (`local-prior-raw-and-prompt.zip`, `final-release-raw.zip`) include per-member SHA-256 and lengths in a root `ARCHIVE_MANIFEST.json` (legacy flat path→meta map). `baseline-tree.zip` has **no** root `ARCHIVE_MANIFEST.json` (tracked-tree snapshot only). Every recorded member of the raw ZIPs was rehashed by `scripts/restore_local_archives.py verify` during review step 9.

| ZIP | Contents | Restore destination |
| --- | --- | --- |
| baseline-tree.zip | Complete tracked baseline and both older publication packages | New scratch checkout |
| local-prior-raw-and-prompt.zip | Prior local raw simulator files and the researcher-supplied prompt bytes | Relative to the scratch checkout |
| final-release-raw.zip | New controls, probes, benchmark records, fitted-input cache and profiling receipts | Relative to the release checkout |

```powershell
git worktree add --detach C:/path/to/dart-ev-baseline archive/pre-final-release
python scripts/restore_local_archives.py verify
python scripts/restore_local_archives.py extract final-release-raw.zip C:/path/to/release-checkout
```

## Review-revision raw ZIPs (step 9)

Unique review-campaign scratch was archived before any cleanup under `%LOCALAPPDATA%/DART-EV-archives/review-revision-step9/` (or `$DART_EV_ARCHIVES/review-revision-step9`). Each ZIP carries a Step 9 `ARCHIVE_MANIFEST.json` (`files` map) and was round-trip verified at creation (`scripts/archive_review_raw.py`).

| ZIP | Source tree | Members (approx.) |
| --- | --- | --- |
| menu-diagnostic-raw.zip | `tmp/menu-diagnostic` | 128 (Step 5 SUMO diagnostic) |
| step8-physical-raw.zip | `tmp/step8-physical` | 519 (Step 8 both-rank / deadline panel) |
| fair-campaign-scratch.zip | `tmp/fair_campaign` | 108 job JSON checkpoints (compact deposit also in git) |
| decisive-fresh-scratch.zip | `tmp/decisive_fresh` | 120 worker checkpoints (compact deposit also in git) |

```sh
python scripts/archive_review_raw.py          # create/update local ZIPs + receipt
python scripts/restore_local_archives.py list
python scripts/restore_local_archives.py verify
python scripts/restore_local_archives.py extract step8-physical-raw.zip tmp/restored-step8
```

The other archives checked at this task's start remain under `%LOCALAPPDATA%/DART-EV-archives/`. Earlier correction inputs and raw outputs are held in `realism-correction-31218479fe16` (runtime fit archive for release / Step 8). Public-source licenses and the local trace restrictions remain applicable. [Prior archive receipt](../results/source/prior/raw_archive_receipt.json) · [Source provenance](data_provenance.md) · [Replication bundle index](../results/verification/replication_bundle.json)

## Obsolete active-tree ZIPs

Superseded active-tree files were archived before removal into `obsolete-active-tree.zip` under three folders of the archives root: `final-consolidation-package3`, `presentation-final-cleanup` and `final-simplification`. Each ZIP carries an `ARCHIVE_MANIFEST.json`, and member checksums are recorded in `results/verification/archives.json` under the matching block. See the [cleanup receipt](cleanup_receipt.md) for the file lists.

```powershell
python scripts/archive_obsolete.py NAME "REASON" PATH [PATH ...]   # archive, verify, record, then remove
# restore one archived path:
python -c "import zipfile,pathlib,os; root=pathlib.Path(os.environ.get('DART_EV_ARCHIVES', pathlib.Path(os.environ['LOCALAPPDATA'])/'DART-EV-archives')); z=zipfile.ZipFile(root/'final-consolidation-package3'/'obsolete-active-tree.zip'); print(z.read('docs/review_revision_progress.md')[:80])"
```
