# Commands

All commands were run from the repository root with `PYTHONPATH=src`.

```text
python -m dart_ev.flagship.review2 freeze
python -m dart_ev.flagship.review2 pairs
python -m dart_ev.flagship.review2 traces
python -m dart_ev.flagship.review2 losses
python -m dart_ev.flagship.review2 k2
python -m dart_ev.flagship.review2 sumo
python -m dart_ev.flagship.review2 direct
python -m dart_ev.flagship.review2 forecast
python -m dart_ev.flagship.review2 timing-pilot
python -m dart_ev.flagship.review2 timing
python -m dart_ev.flagship.review2 analyze-timing
python -m dart_ev.flagship.review2 verify-timing
python -m dart_ev.flagship.review2 timing25
python -m dart_ev.flagship.review2 analyze-timing25
python -m dart_ev.flagship.review2_report
python -m dart_ev.flagship.dataset_update
python -m pytest tests/test_review2.py -q
```

`timing25` resumes from existing files under `results/flagship/review2/timing25/jobs/`. The published dataset, the manuscript, historical deposits and sealed follow-up inputs were not rewritten.
