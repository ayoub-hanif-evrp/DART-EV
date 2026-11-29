# Stage 8 reproduction

Use the frozen Stage 7 inputs at commit `239aa93c9716997bd2eee99fa7a2fd89a76b76f2` and the Stage 8 branch. The original SUMO 1.28.0 executable and its SHA-256 are in the Stage 8 lock. The preflight record binds the prior evidence index and verifies the Stage 5.1 release and earlier manuscript assets. Windows CRLF variants are compared against canonical Git text bytes without rewriting the inherited files.

## Development and fresh execution

The completed lock is immutable. The commands below document phase order on this campaign. Creating a new development lock requires an unused workspace with the same frozen inputs. After Stage 8's existing issue seal, the run command resumes the same finite plan through Stage 7's runner manifests. Retrospective evaluation is available only once the Stage 8 lock has been committed.

```powershell
$python = '.venv/Scripts/python.exe'
& $python scripts/stage8_run.py develop
& $python scripts/stage8_preflight.py
# Commit code, development evidence and the registered protocol.
& $python scripts/stage8_run.py lock
# Commit results/stage8/lock.json before any fresh control.
& $python scripts/stage8_run.py forecast
# Audit and commit issued forecasts, controls, choices and their checksum stamp.
& $python scripts/stage8_run.py run
& $python scripts/stage8_run.py retrospect
& $python scripts/stage8_run.py analyze
& $python scripts/stage8_audit.py
& $python scripts/stage8_check_statistics.py
& $python scripts/stage8_package.py archive
```

The fresh controls execute with 1 s simulation steps and retain the stopped and continuing matched states. The demand generator uses the earlier explicit vehicles, ±45 s jitter and fixed behavior seeds. The launch consumes only the predeclared two demand archetypes, U2 corridor, network and three site proxies. No additional SOC simulations are required.

## Compact regeneration

```powershell
& $python scripts/stage8_run.py retrospect
& $python scripts/stage8_run.py analyze
& $python scripts/stage8_audit.py --compact-only
& $python scripts/stage8_check_statistics.py
& $python scripts/stage8_tables.py
& $python scripts/stage8_figures.py
& $python scripts/stage8_package.py verify
```

The compact bundle contains the measured outcome ledger, predictions, selections, exact continuous thresholds, intervals, plot-linked sources and tables. Run the checksum verifier before changing outputs. The dedicated `stage8_reproduce.py` script makes a clean local sparse checkout and compares regeneration with the committed numerical and plotted files. This check uses frozen compact evidence and invokes no new simulation.

Raw data reside in the isolated `results/stage8/raw/` tree. The receipt identifies the local tarball and member index checksums. Restore by verifying both digests, then extracting to an empty scratch directory with the archive members rooted at `results/stage8/raw/`. Verify each member's stored SHA-256 and length before running the raw audit. The tarball and member index stay local.
