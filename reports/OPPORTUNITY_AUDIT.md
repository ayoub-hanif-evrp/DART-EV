# OPPORTUNITY_AUDIT

Generated UTC: 2026-11-25T23:21:35.887319+00:00

**Verdict:** REVISE

Pilot outcomes: 7560 rows; policies=['S', 'T', 'E', 'F', 'H']

## Gates

- **G1**: PASS — evidence ['reports/DATA_AUDIT.json', 'results/stage1/simulations/*/run_summary.json']
  - denominator: 8
  - numerator: 8
- **G2**: PASS — evidence datasets/charging_stations/processed/sites_primary_snapped.csv
  - continuation_coverage_denominator: 84
  - continuation_coverage_fraction: 1.0
  - continuation_coverage_numerator: 84
- **G3**: PASS — evidence ['C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\results\\stage1\\pilot_od_sample.json', 'results/stage1/energy/validation.json']
  - replay_ok_denominator: 7560
  - replay_ok_fraction: 0.9716931216931217
  - replay_ok_numerator: 7346
- **G4**: FAIL — evidence ['results/stage1/pilot_outcomes.csv', 'results/stage1/energy/validation.json']
  - tt_denominator: 84
  - tt_numerator: 66
- **G5**: PASS — evidence results/stage1/pilot_outcomes.csv
  - denominator: 84
  - numerator: 40
- **G6**: FAIL — evidence results/stage1/pilot_outcomes.csv
  - denominator: 84
  - numerator: 0

## Full gate JSON
```json
{
  "verdict": "REVISE",
  "gates": [
    {
      "gate": "G1",
      "passed": true,
      "numerator": 8,
      "denominator": 8,
      "evidence": [
        "reports/DATA_AUDIT.json",
        "results/stage1/simulations/*/run_summary.json"
      ],
      "details": {
        "five_scenarios_present": true,
        "network_file_present": true,
        "sim_normal_ok": true,
        "sim_rush_hour_ok": true,
        "sim_night_ok": true,
        "sim_friday_prayer_ok": true,
        "sim_ramadan_iftar_ok": true,
        "traffic_workbook_ok": true
      }
    },
    {
      "gate": "G2",
      "passed": true,
      "numerator_sites": 4,
      "denominator_sites_min": 3,
      "continuation_coverage_numerator": 84,
      "continuation_coverage_denominator": 84,
      "continuation_coverage_fraction": 1.0,
      "denominator_coverage_target": 0.8,
      "evidence": "datasets/charging_stations/processed/sites_primary_snapped.csv"
    },
    {
      "gate": "G3",
      "passed": true,
      "numerator_ods": 100,
      "denominator_ods_min": 60,
      "replay_ok_numerator": 7346,
      "replay_ok_denominator": 7560,
      "replay_ok_fraction": 0.9716931216931217,
      "energy_validation_ok": true,
      "denominator_replay_target": 0.8,
      "evidence": [
        "C:\\Users\\AYOUB\\OneDrive - EMSI\\Bureau\\PHD_WORK\\DART-EV\\results\\stage1\\pilot_od_sample.json",
        "results/stage1/energy/validation.json"
      ]
    },
    {
      "gate": "G4",
      "passed": false,
      "tt_numerator": 66,
      "tt_denominator": 84,
      "energy_median_between_regime_kwh": 0.014313247380986466,
      "probe_validation_mae_kwh": 0.13030822909924836,
      "evidence": [
        "results/stage1/pilot_outcomes.csv",
        "results/stage1/energy/validation.json"
      ]
    },
    {
      "gate": "G5",
      "passed": true,
      "numerator": 40,
      "denominator": 84,
      "threshold_kwh": 0.25,
      "evidence": "results/stage1/pilot_outcomes.csv"
    },
    {
      "gate": "G6",
      "passed": false,
      "numerator": 0,
      "denominator": 84,
      "evidence": "results/stage1/pilot_outcomes.csv"
    }
  ],
  "computed_from_artifacts": true,
  "notes": "Thresholds fixed in configs/stage1.yaml; numerators from local files only. GO requires G1\u2013G3 and all of G4\u2013G6.",
  "verdict_rationale": "GO needs joint G4\u2013G6; spatial-only or weak actionable headroom yields REVISE."
}
```