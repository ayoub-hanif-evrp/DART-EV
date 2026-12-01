# Reproducibility and evidence checks

The release uses schema 1 and supports CPython 3.11 or 3.12, with pinned application and figure dependencies in requirements.lock.txt. The local benchmark used CPython 3.12.10 on Windows 11, 24 logical CPUs and 16 GiB installed RAM. The SUMO run used Windows SUMO 1.28.0, with the executable SHA-256 in application_outcomes.json. Matplotlib generates the publication figures.

## Rebuild from compact inputs

1. Install the locked environment from the [README](../README.md).
2. Run python -m pytest for exhaustive, randomized, replay arithmetic and CLI regression checks.
3. Run dart-ev reproduce. It verifies every release SHA-256 and size plus the sealed input hashes. It recomputes the 594 matched benchmark checks and verifies the experienced classification on the compact signed traces. It then regenerates Markdown tables, CSV sources, summaries and six figure pairs under results/final/reproduced.
4. Run python scripts/audit_results.py to independently recalculate the primary paired statistic and confusion counts. The original receipt is included. With raw evidence mounted in its original relative layout, add --with-raw to verify every sealed arc field, every selected route threshold by a forward search, matched raw XML prefix states, exact route identity, terminal times, and signed battery records.

Compact numerical outputs are checked byte for byte. PNG/PDF files are regenerated and checked for completeness. Exact rendering bytes can depend on font/platform. The evidence used for the paper stays in results/final. Run python scripts/manuscript_evidence.py after generating the tables to rebuild the LaTeX numbers from the compact sources.

## Fresh simulator and benchmark runs

Run python scripts/fetch_casablanca.py. It checks the ZIP, decompresses the network and verifies both original archetype route files. Set SUMO_HOME to a SUMO 1.28.0 installation or place SUMO on PATH with matching TraCI and sumolib libraries. Simulator binding checks the installed server version and logs the full binary hash and compact command receipt. The exact executable hash can differ between platform builds.

```sh
dart-ev benchmark --output tmp/benchmark-repeat
dart-ev simulate --output tmp/sumo-repeat
```

The benchmark was executed sequentially as 88 independently launched worker processes. Recorded workers spent 585.2 seconds on construction, updates, queries and out-of-band fingerprints, excluding warmups and startup. Host load and Python allocator behavior can affect elapsed measurements. The experiment includes two repeats per cell and seven distinct seed clusters. Windows process peak working set and POSIX ru_maxrss are analogous process-level peaks with platform-specific accounting. No live traffic data or download is required for the synthetic benchmark and topology-only cases.

From-zero replay stores demand inputs, matching controls, complete invocation records, event logs, battery and tripinfo XML and the sealed forecast cost fields. A verified raw archive and member receipt are local under %LOCALAPPDATA%/DART-EV-archives. The compact archive receipt records its exact relative directory and checksums. New experiments must use an unsealed output directory. Failed technical attempts remain in raw logs. The archived evidence came from the engine at the frozen protocol commit. Later CLI changes let readers select new output paths without modifying that release.

## Conference build

The editable manuscript uses ordinary LaTeX with plainnat and no author or affiliation placeholders. Its layout is provisional because the conference did not publish a template at the 1 December 2026 check. Rebuild numerical inputs with python scripts/manuscript_evidence.py, then run tectonic MANUSCRIPT.tex from paper with a provisioned TeX bundle. [DTA 2027 submissions](https://dta2027.org/submissions/)
