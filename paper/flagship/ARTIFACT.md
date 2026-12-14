# Flagship artifact package

**Branch:** `research/dart-ev-flagship`  
**Results publication commit (Phase 2):** `0e2eb4a`  
**Protocol SHA-256:** `74b37b7590db74701e014c13e9bfb0d351cca146c61d606db28827b1d2e77de4`  
**Holdout traces SHA-256:** see `results/flagship/evidence_closure/provenance.json`  
**Rows SHA-256:** see provenance.json  

## Exact commits vs execution

| Role | Identifier |
|---|---|
| Protocol freeze / preflight runner | `f8e0fd9` |
| Stamped `implementation_commit` in Phase 2 rows | `f8e0fd9…` |
| Actual clean-restart execution tree | `f8e0fd9` + uncommitted OnlineIndex revision sync + SHA-256 seed stability (later in `0e2eb4a`) |
| Executing source hash (key modules) | `provenance.json` → `executing_source_hash_sha256` |
| Phase 2 results publication | `0e2eb4a` |
| Evidence closure + manuscript (this deposit) | HEAD after final push |

**Timeout disclosure:** configured `worker_timeout_s=180`; operational floor `600` s. Do not claim 180 s was strictly enforced.

## Layout

| Path | Contents |
|---|---|
| `configs/flagship/` | Frozen protocol + holdout traces |
| `results/flagship/confirmatory/` | Phase 2 raw rows, analysis, incidents |
| `results/flagship/evidence_closure/` | A1–A7 deposits |
| `results/flagship/application/` | Accessibility / outage application |
| `datasets/intas_ingolstadt/` | Derived topology + provenance (no full GPL net) |
| `paper/flagship/` | Manuscript, bib, figures, this file |
| `src/dart_ev/flagship/` | Runners + figure/analysis scripts |

## Compact regeneration

```text
python -m dart_ev.flagship.evidence_closure --stats-only
python -m dart_ev.flagship.figures_pub
```

Full correctness replay (does not modify timing rows):

```text
python -m dart_ev.flagship.evidence_closure
```

Full Phase 2 re-timing is **not** required for manuscript verification; use deposited `rows.jsonl`.

## Full replication

1. Install Python deps from `pyproject.toml` / environment lock if present.
2. Verify archive integrity scripts under `scripts/`.
3. Confirm protocol and traces checksums against `provenance.json`.
4. Optionally re-run confirmatory (6 h class) — scientific criteria frozen.

## Licensing

- Casablanca-SUMO geometry: Zenodo CC BY 4.0 (cite Attioui; not the algorithm).
- InTAS upstream: GPL-3.0 — do not redistribute contrary to license; derived bounded topology only in-repo.
- Repository license / DOI: **not minted here** (author authorization required).

## Machine-local disclosure

Evidence closure and Phase 2 timings were produced on the author’s Windows workstation.
Absolute wall times are machine-local; paired ratios are the primary comparative quantities.
