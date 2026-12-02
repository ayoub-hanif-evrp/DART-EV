# DART-EV

DART-EV indexes the minimum starting battery charge for up to k distinct charging sites under a fixed arrival deadline. It keeps signed energy samples in order, enforces reserve along the path and reconstructs an exact witness for each retained site. Local forecast changes can add new reachable time states as well as change labels. The online graph discovers those states from the current forecast.

[Research results](results/RESULTS.md) · [Manuscript PDF](paper/MANUSCRIPT.pdf) · [Final report](FINAL_REPORT.md) · [Reproduction](docs/reproducibility.md)

## Run the index

Use Python 3.11 or 3.12.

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

The Casablanca evidence uses a legal passenger footprint and three compatible street-access proxies. The demand and battery observations come from SUMO. Independent probes evaluate forecast error and charging-access thresholds under the modeled scenarios. [Data provenance](docs/data_provenance.md)

The mathematical model and exactness proof specify the finite deterministic semantics. The release protocol covers forecast timing, sample construction and matched validation. Historical releases and original raw evidence are recoverable from the archival tag and checked archives. [Theory](docs/theory.md) · [Frozen protocol](docs/release_protocol.md) · [Evidence matrix](docs/claim_evidence_matrix.md) · [Archive](docs/archives.md)
