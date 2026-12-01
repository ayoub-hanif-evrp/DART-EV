# Legacy research archive

The local annotated tag archive/pre-incremental-routing resolves to commit 25cd85d73e8f843fd2887e3c2bb9d5188ce9ca04 and tree 7b07fde9b09c82e31f655bc15f49e8145ea76d14. The tag preserves the historical prompts, code, experiments, reports and paper. Inspect a historical path with git show archive/pre-incremental-routing:path/to/file. To recover the entire historical tracked checkout independently, use git worktree add --detach path-outside-active-repository archive/pre-incremental-routing.

The verified local-only evidence is under %LOCALAPPDATA%/DART-EV-archives/pre-incremental-25cd85d. Twelve ZIP files total 19,192,494,048 bytes. Each ZIP has a JSON receipt with a complete member name, byte size and SHA-256 index and a digest of the ZIP itself. The archive job reopened every ZIP member, hashed the extracted stream, and repeated the source hash before accepting it. The removal job verified every archive digest and again matched source bytes before retirement. Both jobs ran locally. Staged and unstaged patch files are present and empty at the pre-change revision. Archive manifests reported no unreadable entries under normal Windows permissions. Credential patterns, Git metadata and the active environment were excluded.

To recover local-only evidence, check the requested ZIP against its receipt, extract it into a separate directory using python -m zipfile -e archive.zip recovery-directory, and verify the recovered file hash against the receipt. Paths in the ZIP are workspace-relative. Match the clean Git archival revision separately. Access to this local archive is machine-bound. Share or deposit it only after authorization and license review. The scientific package uses compact fixtures in the active branch and needs no historical stage directory to run.

The retained file closure contains the representative vehicle specification, Type 2-compatible station inventory, Casablanca network and two demand archetypes, and source provenance. The application modules selectively migrate from-zero replay, observations, terminal battery reconciliation and their regression cases. Legacy RCSP, forecast selection, risk policies, historical notebooks and campaign runners are recoverable by archival revision. They are outside the active method's executable workflow.

Archive-excluded nested checkout metadata and reproducible build/cache residue were relocated to workspace-residue within the local archive. This was a reversible move, with archive-eligible non-Git contents hashed before and after. It kept the legacy nested Git metadata physically intact. The cleanup_residue.json receipt records the original and new paths.

Read the path-level retirement ledger with the following check.

```python
from gzip import open
from json import load

with open("docs/legacy_manifest.json.gz", "rt", encoding="utf-8") as stream:
    ledger = load(stream)
print(len(ledger["tracked_retired"]), len(ledger["local_retired"]))
```
