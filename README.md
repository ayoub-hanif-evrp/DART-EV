# DART-EV

DART-EV indexes the minimum starting battery charge for up to *k* distinct charging sites under a fixed arrival deadline. It keeps signed energy samples in order, enforces reserve along the path, reconstructs an exact witness for each retained site, and maintains the reachable time-expanded graph under local forecast revisions.

[Results](results/RESULTS.md) · [Final report](FINAL_REPORT.md) · [Reproduction](docs/reproducibility.md) · [Manuscript PDF](paper/MANUSCRIPT.pdf)

## Scientific status

- Exact distinct-site thresholds under the finite prediction model
- **78.8%** measured top-k label reduction at 100 hypothetical sites (k=2; effective S_x median 6)
- Incremental repair advantages on long localized revisions with repeated queries
- Short equal-service panels show **no clear lifecycle advantage** versus demand-driven search on a maintained graph
- Physical SUMO validation is simulator-scoped; near-reserve prediction remains a limitation

## Install and reproduce

Python 3.11 or 3.12.

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
dart-ev demo
dart-ev build-index examples/tiny_graph.json tmp/index.json --k 2
dart-ev query tmp/index.json 0 12
dart-ev apply-updates tmp/index.json examples/updates.json tmp/updated.json
python -m pytest
dart-ev reproduce
python scripts/verify_final_release.py
```

Casablanca demand and battery observations are simulated on a legal passenger footprint with three street-access proxies. [Data provenance](docs/data_provenance.md) · [Theory](docs/theory.md) · [Evidence matrix](docs/claim_evidence_matrix.md) · [Archives](docs/archives.md)

## Repository layout

- `src/dart_ev/` — method, campaigns, publication builders
- `tests/` — exactness and timing regressions
- `configs/` — active protocols/locks and measurement amendments
- `results/` — authoritative RESULTS, figures, tables, compact evidence, verification
- `docs/` — model, provenance, reproduction, archive index
- `scripts/` — verification, manifests, archive restore
- `paper/` — researcher manuscript (not updated by this software release)
