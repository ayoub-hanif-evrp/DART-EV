# Stage 5.1 P0 and P1 reproducibility

Use Windows, Python 3.12 and the pinned SUMO 1.28.0 installation. The experiment needs the Casablanca-SUMO v2.2 network and Normal and Rush Hour source routes from the recorded archive. Verify `results/stage5_1/provenance.json` before running. SUMO supplies both executables and the TraCI and sumolib Python modules.

```powershell
$env:SUMO_HOME = 'C:\Program Files (x86)\SUMO'
$env:PYTHONPATH = "src;$env:SUMO_HOME\tools"
python -m dart_ev.cli stage5-1 audit
python -m pytest -ra
python -m dart_ev.cli stage5-1 integration --attempt independent-replay
```

The audit command regenerates the compact historical audit under `results/stage5_1/audit/`. Integration verifies the frozen P0/P1 plan, recorded researcher approval, P0 checkpoint and actual input checksums. The attempt name scopes every output. Resume the same name only when its frozen run plan, existing manifests and output hashes agree. An incomplete or invalid execution needs a new attempt. The `--force` flag adds a fresh suffix and retains all previous evidence. Each process uses one SUMO thread. Up to four processes run concurrently.

## Independent raw verification

```powershell
python scripts/stage5_1_verify_raw.py results/stage5_1/raw/p1-02/plan.json results/stage5_1/integration_p1-02
```

Use the matching raw and compact directories for another attempt. The checker uses the Python standard library and reads exact probe IDs from tripinfo, route and event records. It rebuilds clocks, physical routes, endpoints, demand jitter, causal cutoff support, selected energy thresholds, shared roles and the coincidence of pre-decision states. The compact results index the raw per-process manifests. Each manifest includes the actual invocation, seeds, return code, runtime and file checksums. Local raw inputs and trace archives contain the observed execution paths and are kept under `results/stage5_1/raw/`. Tracked artifacts use relative references and checksums.

The acceptance tolerances are those frozen in `configs/stage5_1.yaml`. One-second samples can skip very short internal links. Exact route sequence and exit timestamps come from SUMO's vehroute output, with sampled lane evidence checked in order. Signal and vehicle state are observable fingerprints. The prior demand file supplies provenance for future departures that TraCI does not expose as pending.

On the review workstation, pytest's private temporary directories used a Windows ACL that the test process could not read. The validation launcher applied inherited ACLs only to pytest's temporary-directory creation and passed an explicit fresh temporary root. The optional Stage 1 long simulation test remained skipped. Stage 5.1 runs real SUMO processes through its own bounded command.

## Modified files

| Area | Files |
|---|---|
| Baseline, scope and configuration | `configs/stage5_1.yaml`, the supplied Prompt 05.1, `results/stage5_1/{approvals,freeze,provenance}.json` |
| CLI and shared seed callers | `src/dart_ev/cli.py`, `energy/{probes,paired_probes,battery_parse}.py`, `stage4/{probes,extreme_probes}.py` |
| Legacy Stage 5 corrections | `src/dart_ev/stage5/{analyze,campaign,critical_soc,interference,parallel_probes,teleport_audit,vehroute_parse}.py` |
| P0 and P1 implementation | `src/dart_ev/stage5_1/{__init__,protocol,evidence,outcomes,measurement,legacy_audit,simulator,panel,diagnostics,integration}.py` |
| Independent checks and tests | `scripts/stage5_1_verify_raw.py`, `tests/test_stage5_1_integrity.py`, `tests/test_stage5_estimators.py` |
| Reports and compact result artifacts | `reports/stage5_1/`, `results/stage5_1/audit/`, `results/stage5_1/p0_integrity.json`, `results/stage5_1/integration_p1-02/`, `.gitignore` |
