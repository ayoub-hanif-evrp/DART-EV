# STEP 16C — Replication artifact (research v2)

## Paths

| Path | Purpose |
|---|---|
| **A. Compact regenerate (historical package)** | Rebuild sealed tables/figures from compact deposits |
| **B. Verify v2 deposits** | Checksums for research-v2 results |
| **C. Archive freeze verify** | Byte-check `archive/dart-ev-v1/8ab156a` |
| **D. Optional full experimental re-run** | Confirmatory / pilots — expensive; requires local archives |

Distinguish **table regeneration** (A–C) from **independent experimental replication** (D).

## Environment

```text
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
```

Pinned lock: `requirements.lock.txt`. SUMO is required only for path D / historical physical re-runs.

## Commands (verified as far as this checkout permits)

```text
python -m pytest -q
python -m dart_ev demo
dart-ev reproduce
python scripts/verify_final_release.py
python scripts/build_v2_manifest.py
python scripts/verify_v2_manifest.py
python scripts/verify_dart_ev_v1_archive.py
python -m dart_ev.certified.outage_study
```

Confirmatory compact analysis (no full re-run): inspect
`results/v2/confirmatory/confirmatory-v2-amendment-02/campaign/{summary.json,SCIENTIFIC_REPORT.md,rows.jsonl}`.

Full confirmatory re-execution uses `python -m dart_ev.certified.confirmatory_execute` with an explicit approval string and matching implementation commit; expect multi-hour wall time and local Casablanca `network.json` for panel E.

## Datasets and licensing

| Asset | Redistributable? | How to obtain |
|---|---|---|
| Synthetic external v1 | Yes (in repo) | `datasets/synthetic_external_v1/` |
| Casablanca geometry / sites (compact) | Partial | `datasets/`; listings ≠ live status |
| Machine-local SUMO / fit archives | No (local) | `%LOCALAPPDATA%/DART-EV-archives` via `scripts/restore_local_archives.py` |
| InTAS / MoST | Not fetched | Requires explicit download authorization |

Repository license decision remains **author-reserved** (`decision_required`). Do not mint a DOI/Zenodo deposit without authorization.

## Expected outputs / tolerances

- `verify_v2_manifest.py` → `status: PASS`
- `verify_dart_ev_v1_archive.py` → all **146** archive members match sealed hashes; live `prompts/DART_EV_Cursor_Master_Implementation_Prompt.md` may diverge from the freeze snapshot (dirty-untracked at STEP 00; evolved since)
- Outage study → `status: PASS`, validation `all_match: true`
- Confirmatory summary: `n_rows=1138`, `n_validity_failures=0`, G5 `COMPLETE_NO_GO_CLAIM`

## Certificate checker

Default service verification: evidence mode in `dart_ev.certified.certificate_checker` (`VERIFICATION_EVIDENCE`). Oracle mode is for development sandwiches only.
