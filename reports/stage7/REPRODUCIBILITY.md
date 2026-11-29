# Stage 7 reproduction guide

Use the local `research/stage7-energy-critical` branch. Commands below are from the repository root on Windows with the pinned SUMO 1.28.0 executable and `.venv` used in the evidence. Python package versions, input checksums and project paths are recorded in `preflight.json`. SUMO is invoked as a native process using local TraCI. The source network and two demand files come from Casablanca-SUMO v2.2 and are verified before use. Install or restore those ignored dataset inputs at their pinned paths before a network rerun.

## Local commands

```powershell
$python = '.venv/Scripts/python.exe'
& $python scripts/stage7_preflight.py
& $python scripts/stage7_run.py toy
& $python scripts/stage7_verify.py --physics
& $python scripts/stage7_run.py develop
& $python scripts/stage7_run.py fit
& $python scripts/stage7_verify.py --development
```

Geometry screening uses `stage7_run.py design`, `pilot`, `engineering` and `stage7_manipulation.py`. In a new extension, inspect preflight, physical and development outputs before running `stage7_run.py lock`. Commit the lock and split before running `forecast`. The `resume` entry point requires the committed lock, verifies a saved forecast seal, and resumes any incomplete evaluation from output hashes. Never regenerate a frozen registry after outcome access.

```powershell
& $python scripts/stage7_run.py resume
& $python scripts/stage7_verify.py
& $python scripts/stage7_diagnostics.py
& $python scripts/stage7_tables.py
& $python scripts/stage7_render_verified.py
& $python scripts/stage7_evidence.py archive
& $python scripts/stage7_reproduce_package.py
& $python scripts/stage7_finalize.py
& $python scripts/stage7_evidence.py index
& $python scripts/stage7_evidence.py verify
```

On a compact checkout, run `stage7_verify.py --compact-only` to reconstruct decisions and statistics. To check the frozen compact archive index, run `stage7_evidence.py verify` before regenerating artifacts in a scratch checkout. Clean reconstruction verifies the data-bearing tables, figure source and figure hashes and executes the six-process deterministic SUMO fixture. T09 includes run-specific reproduction details.

The first clean reproduction produced identical physical and event metrics. Saved fixture state digests differed because the accepted original toy ran before the canonical state normalization was finalized. The independent normalized XML read found the same pre-decision structure. The numerical portability check compares measured fields and independently checks complete normalized state trees where the original raw fixture is available. The original and first clean attempts remain preserved.

The first full render stopped at Figure 03 because a color variable reused the third axes name. The original renderer and its lock hash remain intact. The released rendering entry point corrects that local variable conflict and uses the locked comparator in Figure 09. The CSVs, methods, decisions and simulation evidence are the same. The clean reproduction of the released package uses this presentation entry point.

## Raw files

The compact bundle contains an archive manifest and an index of all published Stage 7 artifacts. The full raw simulator inputs, hashes, commands, events, traces, saved state observations and attempt records are local. On authorized access, verify the archive SHA-256 and member-index SHA-256 before extracting into an empty scratch directory. Each member path is relative to `results/stage7/raw/`. Use the member index to verify paths, sizes and individual SHA-256 digests. The independent verifier expects the raw paths beneath that directory. Keep the archive and prior raw evidence accessible until a verified independent copy exists. Full archive distribution requires authorization.
