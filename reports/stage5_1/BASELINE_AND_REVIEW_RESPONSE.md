# Baseline and review response

The reviewed object `34c67b9` resolves to commit `34c67b97f97da358e3647eb1d1b785a2c9a837a7`. The starting branch was `main`, aligned with the local tracking ref `origin/main`. There were no tracked edits. The supplied Prompt 05.1, historical Stage 2 and Stage 5 generated files, and two temporary scripts were untracked. Switch to `stage5-1-integrity-final` before implementation.

Git tree IDs preserve the tracked historical evidence at that commit. The results tree is `6520b3885a9f69b2306095eea842a4da80250657`, reports `5a1fe416e87fa18c6d27180ca3b23049ff0b75c8`, paper `74254f74768005b94ed935f13ce8d12760edef8b`, configs `0c52f35558ad0d6114b9cbbc50fb637d420a8e3e`, and datasets `2487625cb1d34e476990ee32c0e1d427430b417c`. Raw input SHA-256 and executable provenance are recorded separately.

The workstation reported Windows 11 build 26200, Python 3.12.10, 24 logical CPUs and 111.5 GiB free. The installed Windows AMD64 Eclipse SUMO and netconvert are from the 1.28.0 distribution. TraCI is bundled with SUMO and advertises protocol 22. The input network was built with SUMO 1.26.0. Source simulations describe synthetic demand on the Casablanca OSM network. The Casablanca-SUMO v2.2 archive and traffic workbook use CC BY 4.0 per the pinned records. OSM attribution and ODbL apply to underlying map data. The directory-curated inventory has source attribution and uncertain coordinates. Stage 4 holdout policy outcomes remain locked.

| Review finding | Reviewed source | Planned independent evidence |
|---|---|---|
| Probe seed labels did not control SUMO | `stage5/parallel_probes.py:41`, `energy/probes.py:169` | Explicit seed and execution manifest. Validate cross-seed historical join and stochastic SUMO replay. |
| Isolated interference comparator read first XML row | `stage5/interference.py:103–105` | Reparse all 12 files by exact probe ID. Preserve old values. |
| Unknown teleport evidence passed | `stage5/parallel_probes.py:76–81` | Inspect compact historical flags. Use full TraCI events, including negative controls. |
| Background traversal support could include invalid passages | `stage5/vehroute_parse.py` | Require full physical records and cutoff evidence. Instrument junctions on a small network. |
| Critical SOC added current SOC to reserve | `stage5/critical_soc.py:170` | Recompute legacy arithmetic and analyze prospectively using full physical endpoints. |
| Resampled destination IDs collapsed repeated draws | `stage5/analyze.py:46–75` | Prescribed A,A,C draw and legacy diagnostic comparison. |
| Historical gate joins and loss constraints were incomplete | `stage5/gates_v5.py:109–337` | Preserve original decisions. Scope any recalculation to a labeled historical audit with valid inputs and correct coverage denominator. |
