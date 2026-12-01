# DART-EV

DART-EV computes the minimum starting battery energy needed to reach the best k distinct charging sites by one absolute deadline. It builds a backward index on a finite time-expanded network and repairs it after batches of travel-time, energy, arc and site-availability edits.

The index is exact for the input graph, integer signed energy samples, a fixed reserve and capacity, strictly advancing time, and deterministic costs independent of incoming SOC. Distinct sites are independent route alternatives. The method excludes en-route charging, traffic assignment equilibrium, continuous-time guarantees and operational safety claims.

## Install and run

Use Python 3.11 or 3.12. The demo and correctness tests are offline after installation. Linux or macOS setup follows.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -c requirements.lock.txt -e ".[dev,publication]"
dart-ev demo
python -m pytest
dart-ev reproduce
```

On Windows PowerShell, use python -m venv .venv and .venv/Scripts/Activate.ps1 before the same commands. Activation is optional. The Windows executables are also available directly under .venv/Scripts.

```sh
dart-ev validate examples/tiny_graph.json
dart-ev build-index examples/tiny_graph.json tmp/index.json --k 2
dart-ev query tmp/index.json 0 12 --expect-graph examples/tiny_graph.json
dart-ev apply-updates tmp/index.json examples/updates.json tmp/patched.json
dart-ev query tmp/patched.json 0 12
```

The graph and update schema, sentinel, and query restrictions are described in [the model contract](docs/model_contract.md). Use the in-memory Index API for rapid repeated queries or repairs. CLI loads rebuild and compare packed labels to reject corrupt and stale indexes.

## Evidence and verdict

**SUPPORTED_METHOD within the discrete model.** The exhaustive and randomized checks found zero unexplained mismatches. All 88 performance jobs completed. Localized changes gave a 3.59× median paired end-to-end ratio against full compressed rebuild across seven seed clusters, with a 95% bootstrap interval of 2.40–4.81×. Global changes favored rebuild in 20 of 22 pairs. The distinction from closest work is the tested integration of signed feasibility, distinct-site witness compression and mixed batch repair.

Casablanca SUMO evaluated 18 of 32 prespecified slots after 14 had no forecast witness at the requested rank. Eight of the 18 were forecast infeasible and satisfied the experienced deadline and reserve. Forecast error limits this application. The route forecasts cannot support a safety assessment.

The [results](results/final/tables), [numerical sources](results/final/source), [verification records](results/final/verification), [editable paper](paper/MANUSCRIPT.tex), and [claim-evidence matrix](docs/claim_evidence_matrix.md) document the experiment. The [frozen protocol](docs/protocol.md), [theory](docs/theory.md), [literature review](docs/literature_and_novelty.md) and [reproduction guide](docs/reproducibility.md) describe its scope.

For a fresh SUMO repetition, obtain the exact source data with python scripts/fetch_casablanca.py and install SUMO 1.28.0 with its TraCI tools. Run dart-ev simulate --output tmp/sumo-repeat and dart-ev benchmark --output tmp/benchmark-repeat to keep new output separate from the sealed release. Earlier results and drafts are recoverable from the [legacy archive](docs/legacy_archive.md).
