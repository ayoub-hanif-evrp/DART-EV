# Results

This folder is the manuscript results catalog. Figures and tables are rebuilt from deposited measurements. No new experiment is required to regenerate them.

```sh
python -m dart_ev.flagship.manuscript_gallery
python -m dart_ev.flagship.manuscript_gallery --check
```

## Reading order

1. [Manuscript handoff](MANUSCRIPT_HANDOFF.md)
2. [Captions](CAPTIONS.md)
3. Main figures in `figures/main/`
4. Main tables in `tables/main/` and `tables/Manuscript_Tables.docx`
5. Supplementary figures and tables
6. Numeric sources in `source_data/`
7. Claim-to-source map in `CLAIM_SOURCES.csv`

## Evidence retained beside the catalog

Working measurements remain under `flagship/`. Historical compact deposits remain under `source/`, `v2/` and `verification/` because retained checks still read those records. The published dataset archive and the later dataset-update folder are outside this catalog and were not modified by the gallery rebuild.

## Scope

The primary computational claim uses three curated sites. Larger inventories include hypothetical sites. Simulation checks prescribed routes. A failed witness does not prove that no other path is feasible.
