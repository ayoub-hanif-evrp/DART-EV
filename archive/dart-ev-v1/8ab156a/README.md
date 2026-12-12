# DART-EV

DART-EV indexes the minimum starting battery charge for up to *k* distinct charging sites under a fixed arrival deadline. It keeps signed energy samples in order, enforces reserve along the path, reconstructs an exact witness for each retained site, and maintains the reachable time-expanded graph under local forecast revisions.

[Results guide](results/RESULTS.md) · [Final report](FINAL_REPORT.md) · [Inventory](docs/final_release_inventory.md) · [Reproduction](docs/reproducibility.md) · [Manuscript PDF](paper/MANUSCRIPT.pdf)

## Scientific status

- Exact distinct-site thresholds under the finite prediction model (114/114 campaign jobs, 0 threshold mismatches)
- Keeping the two best distinct sites removes **0%** of stored labels with the 3 real sites and **78.8%** at 100 sites (mostly hypothetical)
- Over 100 localized revisions with repeated queries DART-EV is **8.16–10.40×** faster than maintained-graph search (**1.49×** when network-wide changes are mixed in)
- Short workloads show **no clear advantage** over maintained-graph search (design median **0.955×**, 6/16)
- Simulated SUMO validation: 2 incorrectly feasible decisions (second alternative, near-reserve stress) and 4 incorrectly infeasible (deadline stress) in 56 trips

The [results guide](results/RESULTS.md) presents five figures and four tables: study area, charging accessibility, label compression, computational performance and simulated feasibility.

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
- `results/` — RESULTS reading guide, figures, tables, compact evidence, verification
- `docs/` — model, provenance, reproduction, archive index, final inventory
- `scripts/` — verification, manifests, archive restore
- `paper/` — researcher manuscript (not updated by this software release)

## Release tags

- `research-final-v1` — immutable scientific evidence freeze
- `presentation-final-v1` — presentation redesign and repository cleanup (method and outcomes unchanged)
- `results-final-v1` — final five-figure, four-table results package (method and outcomes unchanged)
