# Commands

All commands were run from the repository root with `PYTHONPATH=src`.

```text
python -m dart_ev.flagship.reviewer_followup freeze
python -m dart_ev.flagship.reviewer_followup ledger
python -m dart_ev.flagship.reviewer_followup sumo-reanalyze
python -m dart_ev.flagship.reviewer_followup seal-sumo
python -m dart_ev.flagship.reviewer_followup run-sumo
python -m dart_ev.flagship.reviewer_followup energy-diagnostics
python -m dart_ev.flagship.reviewer_followup counters
python -m dart_ev.flagship.reviewer_followup grids
python -m dart_ev.flagship.reviewer_followup demand
python -m dart_ev.flagship.reviewer_followup forward
python -m dart_ev.flagship.reviewer_followup_verify
python -m dart_ev.flagship.reviewer_followup_report
python -m pytest tests/test_reviewer_followup.py tests/test_full_site_accessibility.py -q
```

The first follow-up `demand` and `forward` clocks excluded initialization. Those job files were moved to `superseded_query_only_timing/` and were not reused. The corrected `demand` and `forward` commands were then rerun into empty directories with initialization included in `cold_ms`.

Raw SUMO files remain in `tmp/reviewer-followup-sumo/`. Historical result directories were not rewritten.
